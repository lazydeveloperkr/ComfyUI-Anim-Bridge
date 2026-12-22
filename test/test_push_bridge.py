import asyncio
import importlib.util
import pathlib
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('bridge_protocol', pathlib.Path(__file__).parents[1] / 'bridge_protocol.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

class Socket:
    def __init__(self): self.messages = []; self.closed = False
    async def send_json(self, message): self.messages.append(message)
    async def close(self, *, code=1000, message=b''):
        self.closed = True
        self.close_code = code

class ProtocolTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.history_reads = []
        self.history_data = {}
        def history(prompt):
            self.history_reads.append(prompt)
            return self.history_data.get(prompt, {})
        self.bridge = module.PushBridge(history)
        self.browser, self.owner = Socket(), Socket()
        self.key = ('session', 'tab')
        await self.bridge.attach(self.key, self.browser)
        await self.bridge.publish(self.key, self.browser, [{'workflowId':'w','name':'W','apiGraph':{'huge':'graph'}}])
        self.selected = self.bridge.metadata()[0]
        self.bridge.clients.add(self.owner)

    async def request(self, request_id='r', **extra):
        payload = {'requestId':request_id,'type':'run',**self.selected,'parameters':{'prompt':'Scene'},**extra}
        task = asyncio.create_task(self.bridge.command(self.owner, payload, lambda _: None))
        await asyncio.sleep(0)
        return task

    async def test_reload_replaces_only_the_predecessor_and_ignores_late_frames(self):
        items = [{'workflowId': str(i), 'name': str(i)} for i in range(4)]
        await self.bridge.publish(self.key, self.browser, items[:3], connection_id='before')
        self.selected = self.bridge.metadata()[0]
        new_key, new = ('session', 'reload'), Socket()
        await self.bridge.attach(new_key, new)
        await self.bridge.publish(new_key, new, items, connection_id='after', replaces='before')
        await asyncio.gather(*self.bridge.closing)
        self.assertEqual(self.browser.close_code, 4001)
        self.assertEqual([w['name'] for w in self.bridge.metadata()], ['0', '1', '2', '3'])
        self.assertEqual(self.owner.messages[-1]['workflows'], self.bridge.metadata())
        await self.bridge.publish(self.key, self.browser, items[:3])
        await self.bridge.detach(self.key, self.browser)
        self.assertEqual(list(self.bridge.browsers), [new_key])
        with self.assertRaisesRegex(ValueError, 'does not match'):
            await self.bridge.command(self.owner, {'requestId': 'stale', 'type': 'run', **self.selected,
                                                   'parameters': {}}, lambda _: None)

    async def test_independent_tabs_with_identical_paths_and_copied_sessions_survive(self):
        items = [{'workflowId': 'w', 'name': 'W'}]
        await self.bridge.publish(self.key, self.browser, items, connection_id='original')
        for key, token, previous in [
            (('session', 'copy'), 'copy', ''),
            (('other', 'tab'), 'other', 'original'),
            (('session', 'new'), 'new', 'obsolete'),
        ]:
            socket = Socket()
            await self.bridge.attach(key, socket)
            await self.bridge.publish(key, socket, items, connection_id=token, replaces=previous)
            # A later workflow update must not be allowed to evict a peer.
            await self.bridge.publish(key, socket, items, connection_id=token, replaces='original')
        self.assertEqual(len({w['id'] for w in self.bridge.metadata()}), 4)
        self.assertFalse(self.browser.closed)

    async def test_overlapping_reconnects_do_not_replay_or_clear_the_new_owner(self):
        task = await self.request()
        middle, latest = Socket(), Socket()
        await self.bridge.attach(self.key, middle)
        await self.bridge.attach(self.key, latest)
        with self.assertRaises(ConnectionError):
            await task
        await self.bridge.publish(self.key, latest, [{'workflowId': 'w', 'name': 'W'}])
        await self.bridge.publish(self.key, middle, [])
        await self.bridge.detach(self.key, self.browser)
        await self.bridge.detach(self.key, middle)
        await asyncio.gather(*self.bridge.closing)
        self.assertTrue(middle.closed and self.browser.closed)
        self.assertFalse(latest.closed)
        self.assertEqual(self.bridge.metadata(), [self.selected])
        self.assertEqual(latest.messages, [])
        self.assertFalse(self.bridge.pending)
        self.bridge.result(self.browser, {'requestId': 'r', 'applied': True, 'promptId': 'late'})
        self.assertFalse(self.bridge.jobs)

    async def test_metadata_is_only_name_id_and_checks_both(self):
        self.assertEqual(set(self.selected), {'id','name'})
        with self.assertRaisesRegex(ValueError,'does not match'):
            await self.bridge.command(self.owner, {'requestId':'r','type':'run',**self.selected,'name':'wrong','parameters':{}},lambda _:None)
        self.assertEqual(self.browser.messages, [])
        self.assertEqual(self.history_reads, [])

    async def test_completion_before_receipt_reads_history_once_and_never_relays_graph(self):
        task = await self.request()
        self.bridge.execution('p')
        self.history_data['p'] = {'p': {'status':{'completed':True},'outputs':{'3':{'images':[{'filename':'x.png','type':'output','apiGraph':'must not relay'}]}}}}
        self.bridge.result(self.browser,{'requestId':'r','applied':True,'promptId':'p','snapshot':{'huge':'graph'}})
        result = await task
        self.assertEqual(result,{'requestId':'r','applied':True,'promptId':'p'})
        await asyncio.gather(*self.bridge.finalizers)
        terminal = self.owner.messages[-1]
        self.assertEqual(terminal['files'],[{'filename':'x.png','type':'output'}])
        self.assertEqual(self.history_reads,['p'])
        self.bridge.execution('p')
        self.assertEqual(self.history_reads,['p'])
        await self.bridge.watch(self.owner,'p')
        self.assertEqual(self.owner.messages[-1],terminal)
        with self.assertRaisesRegex(ValueError,'Duplicate'):
            await self.bridge.command(self.owner,{'requestId':'r','type':'run',**self.selected,'parameters':{}},lambda _:None)

    async def test_error_before_receipt_survives_later_terminal_frame(self):
        task = await self.request()
        self.bridge.execution('p', 'Intentional Anim smoke failure')
        self.bridge.execution('p')
        self.bridge.result(self.browser, {'requestId': 'r', 'applied': True, 'promptId': 'p'})
        await task
        await asyncio.gather(*self.bridge.finalizers)
        self.assertEqual(self.owner.messages[-1]['error'], 'Intentional Anim smoke failure')
        self.assertEqual(self.history_reads, [])

    async def test_30_commands_correlate_out_of_order(self):
        tasks = [await self.request(str(i)) for i in range(30)]
        for i in reversed(range(30)):
            self.bridge.result(self.browser,{'requestId':str(i),'applied':True,'promptId':f'p{i}'})
        self.assertEqual([r['promptId'] for r in await asyncio.gather(*tasks)],[f'p{i}' for i in range(30)])
        self.assertEqual(self.history_reads,[])
        self.assertEqual(len(self.bridge.jobs),30)

    async def test_1000_pending_commands_and_tracked_jobs_do_not_block_submission(self):
        count = 1000
        tasks = [await self.request(str(i)) for i in range(count)]
        self.assertEqual(len(self.bridge.pending), count)
        self.assertEqual(len(self.browser.messages), count)
        for i in reversed(range(count)):
            self.bridge.result(self.browser, {'requestId': str(i), 'applied': True, 'promptId': f'p{i}'})
        results = await asyncio.gather(*tasks)
        self.assertEqual([result['promptId'] for result in results], [f'p{i}' for i in range(count)])
        self.assertEqual(len(self.bridge.jobs), count)
        # None of the earlier generations has finished. New work must still queue.
        extra = await self.request('extra')
        self.bridge.result(self.browser, {'requestId': 'extra', 'applied': True, 'promptId': 'extra'})
        self.assertEqual((await extra)['promptId'], 'extra')
        for prompt_id in list(self.bridge.jobs):
            self.bridge.execution(prompt_id, 'Fixture completed')
        await asyncio.gather(*self.bridge.finalizers)
        self.assertFalse(self.bridge.pending)
        self.assertFalse(self.bridge.jobs)
        completed = [message for message in self.owner.messages if message['event'] == 'completed']
        self.assertEqual(len(completed), count + 1)
        self.assertEqual(len({message['promptId'] for message in completed}), count + 1)

    async def test_accepted_batch_survives_sender_disconnect_before_dispatch_and_receipts(self):
        count = 1000
        for i in range(count):
            self.bridge.submit(self.owner, {'requestId': str(i), 'type': 'run', **self.selected,
                                           'parameters': {'prompt': f'Scene {i}'}}, lambda _: None)
        # Disconnect even before server-owned tasks get their first turn.
        await self.bridge.disconnect(self.owner)
        await asyncio.sleep(0)
        self.assertEqual(len(self.bridge.pending), count)
        self.assertEqual([message['parameters']['prompt'] for message in self.browser.messages],
                         [f'Scene {i}' for i in range(count)])
        # Another disconnect while receipts are pending must not cancel them.
        await self.bridge.disconnect(self.owner)
        for i in range(count):
            self.bridge.result(self.browser, {'requestId': str(i), 'applied': True, 'promptId': f'p{i}'})
        await asyncio.gather(*self.bridge.commands)
        self.assertFalse(self.bridge.commands)
        self.assertFalse(self.bridge.pending)
        self.assertEqual(len(self.bridge.jobs), count)
        self.assertTrue(all(not job['owners'] for job in self.bridge.jobs.values()))
        self.assertFalse(any(message['event'] == 'cancel' for message in self.browser.messages))
        self.assertFalse(self.owner.messages)

    async def test_submit_reports_invalid_target_without_losing_next_command(self):
        self.bridge.submit(self.owner, {'requestId': 'bad', 'type': 'run', **self.selected,
                                       'name': 'wrong', 'parameters': {}}, lambda _: None)
        self.bridge.submit(self.owner, {'requestId': 'good', 'type': 'apply', **self.selected,
                                       'parameters': {}}, lambda _: None)
        await asyncio.sleep(0)
        self.assertEqual(self.owner.messages[0]['requestId'], 'bad')
        self.assertIn('does not match', self.owner.messages[0]['error'])
        self.bridge.result(self.browser, {'requestId': 'good', 'applied': True})
        await asyncio.gather(*self.bridge.commands)
        self.assertEqual(self.owner.messages[-1], {'event': 'result', 'requestId': 'good', 'applied': True})

    async def test_default_command_wait_has_no_automatic_timeout(self):
        with patch.object(module.asyncio, 'wait_for', side_effect=AssertionError('Unexpected deadline')):
            task = await self.request()
            self.assertFalse(task.done())
            self.bridge.result(self.browser, {'requestId': 'r', 'applied': True, 'promptId': 'p'})
            self.assertEqual((await task)['promptId'], 'p')

    async def test_live_requests_remain_deduplicated_after_recent_id_cache_rolls_over(self):
        tasks = [await self.request(str(i)) for i in range(1100)]
        self.assertNotIn('0', self.bridge.seen)
        duplicate = {'requestId': '0', 'type': 'run', **self.selected, 'parameters': {}}
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            await self.bridge.command(self.owner, duplicate, lambda _: None)
        for i in range(1100):
            self.bridge.result(self.browser, {'requestId': str(i), 'applied': True, 'promptId': f'p{i}'})
        await asyncio.gather(*tasks)
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            await self.bridge.command(self.owner, duplicate, lambda _: None)
        self.assertEqual(len(self.browser.messages), 1100)

    async def test_native_dispatch_targets_one_client_and_connection(self):
        delivered = []
        self.bridge.dispatch_browser = lambda client, message: delivered.append((client, message))
        await self.bridge.publish(self.key, self.browser, [{'workflowId': 'w', 'name': 'W'}], 'native-client', 'connection-1')
        self.assertEqual(delivered[0][0], 'native-client')
        self.assertEqual(delivered[0][1]['event'], 'ready')
        task = await self.request()
        client, message = delivered[-1]
        self.assertEqual(client, 'native-client')
        self.assertEqual(message['bridgeSessionId'], 'session')
        self.assertEqual(message['bridgeTabId'], 'tab')
        self.assertEqual(message['bridgeConnectionId'], 'connection-1')
        self.assertEqual(message['event'], 'command')
        self.assertFalse(self.browser.messages)
        self.bridge.result(self.browser, {'requestId': 'r', 'applied': True, 'promptId': 'p'})
        self.assertEqual((await task)['promptId'], 'p')

    async def test_missing_native_socket_fails_without_waiting_for_timeout(self):
        self.bridge.dispatch_browser = lambda *_: self.fail('Must never broadcast')
        with self.assertRaisesRegex(ConnectionError, 'execution socket is not ready'):
            await (await self.request())
        self.assertFalse(self.bridge.pending)
        self.assertFalse(self.browser.messages)

    async def test_timeout_cancels_without_replay_and_late_receipt_is_ignored(self):
        payload={'requestId':'r','type':'run',**self.selected,'parameters':{}}
        with self.assertRaises(asyncio.TimeoutError):
            await self.bridge.command(self.owner,payload,lambda _:None,timeout=0.001)
        self.assertEqual(self.browser.messages[-1],{'event':'cancel','requestId':'r'})
        self.bridge.result(self.browser,{'requestId':'r','applied':True,'promptId':'late'})
        self.assertFalse(self.bridge.jobs)
        self.assertFalse(self.bridge.pending)

    async def test_disconnect_cancels_pending_and_new_connection_accepts_new_request(self):
        task=await self.request()
        await self.bridge.detach(self.key,self.browser)
        with self.assertRaises(ConnectionError): await task
        other=Socket();await self.bridge.attach(self.key,other)
        await self.bridge.publish(self.key,other,[{'workflowId':'w','name':'W'}])
        task=await self.request('new')
        self.bridge.result(other,{'requestId':'new','applied':True,'promptId':'p'})
        self.assertEqual((await task)['promptId'],'p')

    async def test_browser_disconnect_does_not_interrupt_native_completion(self):
        task=await self.request()
        self.bridge.result(self.browser,{'requestId':'r','applied':True,'promptId':'p'})
        await task
        await self.bridge.detach(self.key,self.browser)
        self.history_data['p']={'p':{'status':{'completed':True},'outputs':{'3':{'images':[{'filename':'x.png'}]}}}}
        self.bridge.execution('p')
        await asyncio.gather(*self.bridge.finalizers)
        self.assertEqual(self.owner.messages[-1]['event'],'completed')
        self.assertFalse(self.bridge.jobs)
        other=Socket();await self.bridge.attach(self.key,other)
        self.assertFalse(any(e['event']=='command' for e in other.messages))

    async def test_failure_and_unknown_watch_are_explicit_and_bounded(self):
        task=await self.request()
        self.bridge.result(self.browser,{'requestId':'r','applied':True,'promptId':'p'})
        await task;self.bridge.execution('p','Intentional failure')
        await asyncio.gather(*self.bridge.finalizers)
        self.assertEqual(self.owner.messages[-1]['error'],'Intentional failure')
        self.assertEqual(self.history_reads,[])
        await self.bridge.watch(self.owner,'unknown')
        self.assertIn('no longer tracks',self.owner.messages[-1]['error'])

    async def test_sample_identity_is_checked_and_graph_goes_only_to_browser(self):
        sample={'id':'anim-sample/qwen21_firstframe_anim.json','name':'qwen21_firstframe_anim.json'}
        task=asyncio.create_task(self.bridge.command(self.owner,{'requestId':'sample','type':'apply',**sample,'parameters':{'scene':'x'}},lambda _:{'nodes':[1]}))
        await asyncio.sleep(0)
        self.assertEqual(self.browser.messages[-1]['sample'],{'nodes':[1]})
        self.bridge.result(self.browser,{'requestId':'sample','applied':True})
        self.assertNotIn('sample',await task)
        with self.assertRaises(ValueError):
            await self.bridge.command(self.owner,{'requestId':'bad','type':'run',**sample,'name':'other','parameters':{}},lambda _:{'nodes':[1]})
