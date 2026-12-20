"""Run a bounded WinRT operation from a synchronous action handler."""
import asyncio
from concurrent.futures import ThreadPoolExecutor


def run_winrt(operation, *args):
    def run():
        return asyncio.run(asyncio.wait_for(operation(*args), timeout=15))

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return run()
    with ThreadPoolExecutor(max_workers=1) as executor:
        return executor.submit(run).result()
