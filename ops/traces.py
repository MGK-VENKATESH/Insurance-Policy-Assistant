"""Use the isolated V5 tools environment. Export synthetic or metadata-only spans to loopback."""
import json,os,sys,threading,gzip
from pathlib import Path
from http.server import BaseHTTPRequestHandler,HTTPServer
from langfuse import Langfuse
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest

def main():
    received=[]
    class Sink(BaseHTTPRequestHandler):
        def do_POST(self):
            body=self.rfile.read(int(self.headers['Content-Length']))
            if self.headers.get('Content-Encoding')=='gzip':body=gzip.decompress(body)
            r=ExportTraceServiceRequest.FromString(body)
            received.extend(s.name for g in r.resource_spans for group in g.scope_spans for s in group.spans)
            self.send_response(200);self.end_headers()
        def log_message(self,*args):pass
    test='--check' in sys.argv
    if test:
        server=HTTPServer(('127.0.0.1',0),Sink)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        port=server.server_port
    else:port=3000
    client=Langfuse(base_url=f'http://127.0.0.1:{port}',public_key='local-test' if test else os.environ['LANGFUSE_PUBLIC_KEY'],secret_key='local-test' if test else os.environ['LANGFUSE_SECRET_KEY'])
    files=sorted(Path('data/v5/telemetry').glob('*.json'))
    if not files:raise SystemExit('Run a baseline request first.')
    for path in files:
        row=json.loads(path.read_text())
        with client.start_as_current_span(name='t13-baseline',input=row.get('example',{}).get('question','redacted'),output=row.get('example',{}).get('answer','redacted'),metadata={k:v for k,v in row.items() if k not in ('example','stages')}) as root:
            for stage,ms in row['stages'].items():
                data=row.get('example',{})
                with client.start_as_current_span(name=stage,metadata={'measured_ms':ms},input=data.get('prompt') if stage=='generation' else None,output=data.get('ranking') if stage=='retrieval' else None):pass
    client.flush()
    if test:
        server.shutdown()
        assert {'t13-baseline','retrieval','generation','verification'}<=set(received),received
        print('Local OTLP capture',len(received),sorted(set(received)))
if __name__=='__main__':main()
