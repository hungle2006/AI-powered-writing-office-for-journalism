import unittest,io,json
from unittest.mock import patch
from live_ai import call_provider,execute,Problem
class Response(io.BytesIO):
 def __enter__(self):return self
 def __exit__(self,*args):self.close()
A={"provider":"Groq","model":"test-model","connection":"primary"}
B={"provider":"OpenRouter Free","model":"test/model:free","connection":"backup"}
G={"provider":"Google Gemini","model":"gemini-3.5-flash-lite","connection":"gemini"}
ENV={"OFFICE_AI_KEY_A":"fixture-a","OFFICE_AI_KEY_B":"fixture-b","OFFICE_AI_KEY_G":"fixture-g","OFFICE_AI_FREE_CONNECTIONS":json.dumps([{**A,"key_env":"OFFICE_AI_KEY_A","free_confirmed":True},{**B,"key_env":"OFFICE_AI_KEY_B","free_confirmed":True},{**G,"key_env":"OFFICE_AI_KEY_G","free_confirmed":True}])}
# Small enough for every byte limit, deep enough for Python's JSON decoder.
DEEP=b"["*100000+b"]"*100000
class MalformedProviderResponse(unittest.TestCase):
 def test_deeply_nested_json_is_a_classified_invalid_response_without_replay(self):
  frame=lambda o:b"data: "+json.dumps(o).encode()+b"\r\n\r\n"
  text={"candidates":[{"content":{"parts":[{"text":"visible"}]}}]}
  for slot,body in ((A,DEEP),(G,frame(text)+b"data: "+DEEP+b"\r\n\r\n")):
   with self.subTest(provider=slot["provider"]),patch("live_ai.build_opener") as opener:
    opener.return_value.open.return_value=Response(body)
    with self.assertRaises(Problem) as fail:call_provider((slot["provider"],slot["model"],slot["connection"]),"fixture","mia","draft","task")
    self.assertEqual(fail.exception.status,502)
    self.assertEqual(fail.exception.diagnostic["code"],"invalid_response")
    self.assertEqual(fail.exception.diagnostic["http_status"],200)
    self.assertEqual(opener.return_value.open.call_count,1)
 def test_deeply_nested_json_never_falls_back_or_escapes_execute(self):
  for slot,body in ((A,DEEP),(G,b"data: "+DEEP+b"\r\n\r\n")):
   with self.subTest(provider=slot["provider"]),patch("live_ai.build_opener") as opener:
    opener.return_value.open.return_value=Response(body)
    result=execute({"role":"mia","mode":"task","task":"Fixture","free":True,"consent":True,"primary":slot,"fallback":B,"auto":True},ENV)
    self.assertEqual(result["status"],"failed")
    self.assertEqual(result["diagnostic"]["code"],"invalid_response")
    self.assertEqual([x["slot"] for x in result["attempts"]],["primary"])
    self.assertEqual(opener.return_value.open.call_count,1)
if __name__=="__main__":unittest.main()
