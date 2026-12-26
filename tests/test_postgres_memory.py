import asyncio
import json
import os
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest
from langchain_core.messages import AIMessage, HumanMessage

from app.agent.core.graph import build_graph
from app.agent.memory.postgres import postgres_memory


@pytest.mark.skipif(not os.getenv("DESKPILOT_TEST_POSTGRES"), reason="Requires isolated local PostgreSQL")
def test_reopen_conversation(allowed_query):
    async def run():
        url = os.environ["DESKPILOT_TEST_POSTGRES"]
        alice, bob = str(uuid4()), str(uuid4())
        model = Mock()
        model.ainvoke = AsyncMock(return_value=AIMessage(content="OK"))

        async def ask(graph, user, text):
            await graph.ainvoke(
                {"messages": [HumanMessage(content=text)]},
                config={"configurable": {"thread_id": user}},
                context={"tools": []},
            )
            return [m.text for m in model.ainvoke.await_args.args[0][1:]]

        async with postgres_memory(url, sslmode="disable") as saver:
            assert await ask(build_graph(model, saver), alice, "Blue") == ["Blue"]

        async with postgres_memory(url, sslmode="disable") as saver:
            try:
                graph = build_graph(model, saver)
                assert await ask(graph, bob, "Hello") == ["Hello"]
                assert await ask(graph, alice, "Color?") == ["Blue", "OK", "Color?"]
            finally:
                await saver.adelete_thread(alice)
                await saver.adelete_thread(bob)

    asyncio.run(run())


@pytest.mark.skipif(not os.getenv("DESKPILOT_TEST_POSTGRES"), reason="Requires isolated local PostgreSQL")
def test_incremental_summary_survives_reconnect(allowed_query):
    async def run():
        url = os.environ["DESKPILOT_TEST_POSTGRES"]
        alice, bob = str(uuid4()), str(uuid4())
        config = {"configurable": {"thread_id": alice}}
        model = Mock()
        summaries = []
        prompts = []

        async def respond(messages):
            if messages[0].text.startswith("Update the conversation summary"):
                summaries.append(json.loads(messages[1].text))
                if len(summaries) == 2:
                    raise TimeoutError()
                return AIMessage(content=f"Summary {len(summaries)}")
            prompts.append([m.text for m in messages[1:]])
            return AIMessage(content="OK")

        model.ainvoke = AsyncMock(side_effect=respond)
        initial = [HumanMessage(content="original " * 5000), AIMessage(content="First reply")]
        for i in range(3):
            initial.extend([HumanMessage(content=f"Recent {i}"), AIMessage(content=f"Reply {i}")])
        initial.append(HumanMessage(content="Next"))
        async with postgres_memory(url, sslmode="disable") as saver:
            graph = build_graph(model, saver)
            await graph.ainvoke({"messages": initial}, config=config, context={"tools": []})
            assert len(summaries) == 1
            assert summaries[0]["previous_summary"] == ""

        async with postgres_memory(url, sslmode="disable") as saver:
            try:
                graph = build_graph(model, saver)
                saved = (await graph.aget_state(config)).values
                assert saved["summary"] == "Summary 1"
                assert [m.text for m in saved["messages"]] == [m.text for m in initial[2:]] + ["OK"]

                async def ask(user, text):
                    return await graph.ainvoke(
                        {"messages": [HumanMessage(content=text)]},
                        config={"configurable": {"thread_id": user}},
                        context={"tools": []},
                    )

                await ask(bob, "Hello")
                assert prompts[-1] == ["Hello"]
                await ask(alice, "Follow up")
                assert prompts[-1][0] == "Earlier conversation summary: Summary 1"
                assert len(summaries) == 1

                failed = await ask(alice, "long " * 8000)
                assert failed["summary"] == "Summary 1"
                assert failed["messages"][0].text == "Recent 0"
                await ask(alice, "Retry")
                updated = (await graph.aget_state(config)).values
                assert updated["summary"] == "Summary 3"
                assert summaries[-1]["previous_summary"] == "Summary 1"
                assert [m["text"] for m in summaries[-1]["exchanges"]] == [
                    m.text for m in initial[2:8]
                ]
                assert updated["messages"][0].text == "Next"
            finally:
                await saver.adelete_thread(alice)
                await saver.adelete_thread(bob)

    asyncio.run(run())
