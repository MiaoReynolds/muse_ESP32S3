import json
import unittest
import minimax_tts as tts

class MiniMaxTests(unittest.TestCase):
    def test_correct_overseas_endpoint_and_voice(self):
        request = tts.build_request('你好', {}, {'service': 'minimax', 'api_key': 'synthetic-placeholder'})
        self.assertEqual(request.full_url, 'https://api.minimax.io/v1/t2a_v2')
        body = json.loads(request.data)
        self.assertEqual(body['voice_setting']['voice_id'], 'Chinese (Mandarin)_Cute_Spirit')
        self.assertEqual(body['language_boost'], 'Chinese')
        self.assertFalse(body['stream'])

    def test_other_provider_key_not_sent(self):
        with self.assertRaises(tts.CloudTTSError):
            tts.build_request('你好', {}, {'service': 'byteplus', 'api_key': 'synthetic-placeholder'})

    def test_hex_audio(self):
        data = {'base_resp': {'status_code': 0}, 'data': {'status': 2, 'audio': b'ID3test'.hex()}}
        self.assertEqual(tts.decode_response(json.dumps(data).encode()), b'ID3test')

    def test_business_error_is_not_audio_or_sensitive_message(self):
        with self.assertRaises(tts.CloudTTSError) as caught:
            tts.decode_response(b'{"base_resp":{"status_code":1008,"status_msg":"private-placeholder"}}')
        self.assertEqual(str(caught.exception), 'MiniMax service code 1008 (API 余额不足 / insufficient balance)')

    def test_invalid_and_incomplete_audio(self):
        for data in ({'base_resp': {'status_code': 0}, 'data': None},
                     {'base_resp': {'status_code': 0}, 'data': {'status': 1, 'audio': '494433'}},
                     {'base_resp': {'status_code': 0}, 'data': {'status': 2, 'audio': 'bad-hex'}},
                     {'base_resp': {'status_code': 0}, 'data': {'status': 2, 'audio': ''}}):
            with self.subTest(data=data), self.assertRaises(tts.CloudTTSError):
                tts.decode_response(json.dumps(data).encode())

if __name__ == '__main__':
    unittest.main()
