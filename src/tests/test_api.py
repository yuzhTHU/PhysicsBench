"""Offline checks for the text chat provider adapters."""
import io
import json
import unittest
from unittest.mock import patch

from physicsbench.api import BaseAPI, DeepseekAPI, OpenRouterAPI
from physicsbench.model import DEFAULT_BASE, Provider


class APITests(unittest.TestCase):
    def test_each_client_sends_chat_to_its_own_endpoint(self):
        messages = [
            {"role": "system", "content": "请用中文回答"},
            {"role": "assistant", "content": "好的。"},
            {"role": "user", "content": "什么是波？"},
        ]
        reply = "波是扰动的传播。"
        providers = (
            (DeepseekAPI, "deepseek-v4-flash", "https://api.deepseek.com/chat/completions", "deepseek-test-key"),
            (OpenRouterAPI, "deepseek/deepseek-v4-flash", "https://openrouter.ai/api/v1/chat/completions", "openrouter-test-key"),
        )
        keys = {"DEEPSEEK_API_KEY": "deepseek-test-key", "OPENROUTER_API_KEY": "openrouter-test-key"}
        for client_class, model, url, key in providers:
            with self.subTest(client=client_class.__name__), patch.dict("os.environ", keys):
                payload = {"choices": [{"message": {"content": reply, "reasoning_content": "unused"}}]}
                with patch("physicsbench.model.urlopen", return_value=io.BytesIO(json.dumps(payload).encode())) as post:
                    client: BaseAPI = client_class(model=model)
                    self.assertEqual(client.chat(message=messages, timeout=9), reply)
                request = post.call_args.args[0]
                self.assertEqual(request.full_url, url)
                self.assertEqual(request.get_method(), "POST")
                self.assertEqual(request.get_header("Authorization"), f"Bearer {key}")
                self.assertEqual(json.loads(request.data), {"model": model, "messages": messages})
                self.assertEqual(post.call_args.kwargs["timeout"], 9)

    def test_shared_transport_reports_an_empty_completion(self):
        with patch.dict("os.environ", {"DEEPSEEK_API_KEY": "deepseek-test-key"}):
            client = DeepseekAPI("deepseek-v4-flash")
        with patch("physicsbench.model.urlopen", return_value=io.BytesIO(b'{"choices": []}')):
            with self.assertRaisesRegex(ValueError, "no chat completion"):
                client.chat([{"role": "user", "content": "Hello"}])

    def test_structured_chat_still_requests_and_parses_json(self):
        with patch.dict("os.environ", {"OPENROUTER_API_KEY": "openrouter-test-key"}):
            provider = Provider("test/model", DEFAULT_BASE, "OPENROUTER_API_KEY")
        payload = {"choices": [{"message": {"content": "```json\n{\"score\": 5}\n```"}}]}
        with patch("physicsbench.model.urlopen", return_value=io.BytesIO(json.dumps(payload).encode())) as post:
            self.assertEqual(provider.chat_json("Reply in JSON.", {"question": "A"}), {"score": 5})
        request = json.loads(post.call_args.args[0].data)
        self.assertEqual(request["response_format"], {"type": "json_object"})
        self.assertEqual(json.loads(request["messages"][1]["content"]), {"question": "A"})
