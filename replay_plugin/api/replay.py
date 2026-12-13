from agent import AgentContext
from helpers import history
from helpers.api import ApiHandler, Request, Response
from helpers.defer import DeferredTask, THREAD_BACKGROUND


class Replay(ApiHandler):
    async def process(self, input: dict, request: Request) -> dict | Response:
        agent = AgentContext.get(input["context"]).agent0
        text = input.get("content")
        if text is None:
            messages = [m for m in agent.history.all_messages() if input["first"] <= int(m.sequence or 0) <= input["last"]]
            text = history.output_text([out for m in messages for out in m.output()], "assistant", "user")
        if not input.get("system"):
            return {"chars_in": len(text), "content": text}

        async def call():
            return await agent.call_utility_model(
                system=input["system"], message=input["message"].replace("{{content}}", text[-80000:]), background=True
            )

        task = DeferredTask(thread_name=THREAD_BACKGROUND)
        task.start_task(call)
        return {"chars_in": len(text), "text": str(await task.result() or "")}
