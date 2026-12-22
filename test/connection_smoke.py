"""Exercise an isolated local ComfyUI server without loading a model."""
import argparse
import asyncio
import uuid

import aiohttp


async def run(port):
    base = f'http://127.0.0.1:{port}/anim_bridge/v1'
    session = uuid.uuid4().hex
    async with aiohttp.ClientSession() as client:
        async def count():
            async with client.get(base + '/workflows') as response:
                response.raise_for_status()
                return len((await response.json())['workflows'])

        async def expect(expected, seconds=5):
            async def wait():
                while await count() != expected:
                    await asyncio.sleep(0.1)
            await asyncio.wait_for(wait(), seconds)

        async def connect(tab, token, size, previous=''):
            socket = await client.ws_connect(base + '/events', autoping=False, params={
                'role': 'browser', 'session_id': session, 'tab_id': tab,
            })
            ready = await socket.receive_json(timeout=5)
            if ready.get('bridgeVersion') != 13:
                raise RuntimeError('This check requires Bridge 13')
            await socket.send_json({
                'event': 'metadata', 'bridgeConnectionId': token, 'replacesConnectionId': previous,
                'workflows': [{'workflowId': str(i), 'name': f'Test {i}'} for i in range(size)],
            })
            return socket

        async def replaced(socket):
            frame = await socket.receive(timeout=5)
            if frame.type != aiohttp.WSMsgType.CLOSE or frame.data != 4001:
                raise AssertionError('Expected the previous socket to be retired')

        if await count():
            raise RuntimeError('Use a separate test server with no open workflows')
        first = await connect('first', 'a', 3)
        await expect(3)
        reload = await connect('second', 'b', 4, 'a')
        await replaced(first)
        await expect(4)
        current = await connect('second', 'c', 4)
        await replaced(reload)
        await expect(4)

        async def answer_pings():
            async for frame in current:
                if frame.type == aiohttp.WSMsgType.PING:
                    await current.pong(frame.data)

        listener = asyncio.create_task(answer_pings())
        try:
            # Keep one transport open without reading or replying to any ping.
            silent = await connect('silent', 'd', 3)
            await expect(7)
            await expect(4, seconds=105)
            if current.closed:
                raise AssertionError('The responsive browser was removed')
            await silent.close()
        finally:
            await current.close()
            await listener
        await expect(0)
        print('Reload, reconnect, heartbeat expiry and clean shutdown passed.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, required=True)
    asyncio.run(run(parser.parse_args().port))
