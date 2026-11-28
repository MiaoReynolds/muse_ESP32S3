import json
import unittest
from minimax_translate import decode_response
from volcengine_tts import CloudTTSError

class TranslationTests(unittest.TestCase):
    def response(self, text, finish='stop'):
        return json.dumps({'choices': [{'finish_reason': finish, 'message': {'content': text}}]}).encode()

    def test_spoken_translation_only(self):
        self.assertEqual(decode_response(self.response('おかえりなさい。')), 'おかえりなさい。')

    def test_reject_truncation_reasoning_and_untranslated_text(self):
        for raw in (self.response('こんにちは', 'length'), self.response('<think>test</think>こんにちは'),
                    self.response('欢迎回来'), b'{}', b'not json'):
            with self.subTest(raw=raw), self.assertRaises(CloudTTSError):
                decode_response(raw)

    def test_sanitized_service_error(self):
        with self.assertRaisesRegex(CloudTTSError, '^MiniMax translation service code 1008$'):
            decode_response(b'{"base_resp":{"status_code":1008,"status_msg":"private"}}')
