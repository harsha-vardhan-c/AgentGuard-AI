"""Tests wire-format parsing using mocked responses; not a real Gemini call."""

import unittest, json, httpx
from unittest.mock import patch
from agentguard import agent, config


class GeminiAdapterTests(unittest.IsolatedAsyncioTestCase):
    async def test_function_call_and_usage(self):
        observed = {}

        def response(request):
            observed["headers"] = request.headers
            observed["payload"] = json.loads(request.content)
            return httpx.Response(
                200,
                json={
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {
                                        "functionCall": {
                                            "name": "search_tickets",
                                            "args": {},
                                        }
                                    }
                                ]
                            }
                        }
                    ],
                    "usageMetadata": {
                        "promptTokenCount": 20,
                        "candidatesTokenCount": 8,
                    },
                },
            )

        actual = httpx.AsyncClient

        def client(**kwargs):
            return actual(
                transport=httpx.MockTransport(response), trust_env=False, **kwargs
            )

        tool = {
            "name": "search_tickets",
            "description": "List your tickets",
            "parameters": {"type": "object", "properties": {}, "required": []},
        }
        with (
            patch.object(config, "GEMINI_KEY", "test-key"),
            patch.object(agent.httpx, "AsyncClient", client),
        ):
            plans, usage = await agent.gemini_plan("Show my tickets", "E001", [tool])
        tool_name, args, q = plans[0]
        self.assertEqual(tool_name, "search_tickets")
        self.assertEqual(args, {})
        self.assertIsNone(q)
        self.assertEqual(usage["promptTokenCount"], 20)
        self.assertEqual(observed["headers"]["x-goog-api-key"], "test-key")
        self.assertNotIn("capability", json.dumps(observed["payload"]))

    async def test_missing_key_fails_closed(self):
        with patch.object(config, "GEMINI_KEY", ""):
            with self.assertRaises(RuntimeError):
                await agent.gemini_plan("status", "E001", [])
