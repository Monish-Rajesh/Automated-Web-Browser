import asyncio
from patchright.async_api import Playwright, async_playwright
from langchain_google_genai import ChatGoogleGenerativeAI

import os
import tools as my_tools
import fake_tools
import utilities as util
from dotenv import load_dotenv
import time

load_dotenv()

async def run_automation(user_prompt: str, log_callback=None):
    if log_callback is None:
        def log_callback(message: str):
            print(message)

    base_dir = os.path.dirname(os.path.abspath(__file__))
    systemprompt_path = os.path.join(base_dir, "systemprompt.md")
    context_path = os.path.join(base_dir, "context.txt")

    async with async_playwright() as playwright:
        # Getting the system prompt
        with open(systemprompt_path, "r", encoding="utf-8") as f:
            system_prompt = f.read()

        # Setup
        google = playwright.chromium
        browser = await google.launch(headless=False, slow_mo=500)
        page = await browser.new_page()
        await page.goto("https://www.google.com/")

        # Tools setup
        tools = fake_tools.make_tools(page=page)
        llm = ChatGoogleGenerativeAI(model="gemini-2.0-flash")
        llm_with_tools = llm.bind_tools(tools=tools)

        # Context setup
        open(context_path, 'w').close()

        # Prompt setup
        formatted_prompt = system_prompt.format(
            user_prompt=user_prompt,
            curr_url=str(page.url),
            prev_responses="none because first cycle",
            context="none because first cycle",
            tool_resp="none because first cycle"
        )

        raw_output = llm_with_tools.invoke(formatted_prompt)

        final_result = None
        in_use = True
        while in_use:
            log_callback(str(raw_output.content))

            res = await my_tools.run_tool_function(page, raw_output)
            log_callback(str(res))

            if 'llm_final' in res:
                final_result = res
                in_use = False
                break

            util.add_interaction(raw_output.content)

            curr_url = str(page.url)
            prev_responses = util.history

            with open(context_path, "r", encoding="utf-8") as f:
                context = f.read()
            tool_resp = res

            with open(systemprompt_path, "r", encoding="utf-8") as f:
                system_prompt = f.read()
            new_prompt = system_prompt.format(
                user_prompt=user_prompt,
                curr_url=curr_url,
                prev_responses=prev_responses,
                context=context,
                tool_resp=tool_resp
            )

            raw_output = llm_with_tools.invoke(new_prompt)

        try:
            await browser.close()
        except Exception:
            pass

        # Process and clean final_result for GUI display
        # Example: final_result might be a dict or string; customize as needed
        if isinstance(final_result, dict):
            # Try to extract summary key or fallback
            display_result = final_result.get("summary", str(final_result))
        else:
            display_result = str(final_result)

        return display_result


async def main_cli():
    user_prompt = input("Enter task: ")
    result = await run_automation(user_prompt)
    print(result)

if __name__ == "__main__":
    asyncio.run(main_cli())
