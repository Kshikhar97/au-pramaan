"""Exercise Chromium's actual navigation-abort behavior without AU traffic."""
import json,threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from unittest.mock import patch
from pramaan.fetch import _browser

def main():
 class Handler(BaseHTTPRequestHandler):
  def do_GET(self):
   self.send_response(304);self.send_header('ETag','TEST_TAG');self.end_headers()
  def log_message(self,*args):pass
 server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
 threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with patch('pramaan.fetch.robots.require'),patch('pramaan.fetch._pace'):
   result=_browser(f'http://127.0.0.1:{server.server_port}/TEST',{'If-None-Match':'TEST_TAG'})
  assert result[1]==304 and result[3]==b'' and result[4]['etag']=='TEST_TAG'
  report={'transport':'real Chromium against local HTTP server','status':304,'body_bytes':0,'etag':'TEST_TAG','au_requests':0}
  Path('bench/results/browser_304.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
  print(report)
 finally:server.shutdown()

if __name__=='__main__':main()
