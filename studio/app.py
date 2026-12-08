import asyncio
from contextlib import asynccontextmanager
from io import BytesIO
import json
import os
import re
import time
import uuid
from urllib.parse import urlparse

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from studio.core import ROOT, Brief, Edit, Reference, Store, citation_review, messages, now, prepare


class LocalModel:
    def __init__(self):
        self.base = os.environ.get('STUDIO_MODEL_URL','http://127.0.0.1:8120/v1').rstrip('/')
        self.model = os.environ.get('STUDIO_MODEL','Qwen/Qwen3.6-27B')
        self.key = os.environ.get('STUDIO_MODEL_KEY','')

    @property
    def headers(self):
        return {'Authorization':f'Bearer {self.key}'} if self.key else {}

    async def health(self):
        try:
            async with httpx.AsyncClient(timeout=3, trust_env=False) as client:
                response = await client.get(self.base+'/models',headers=self.headers)
                response.raise_for_status()
                data = response.json()
                ready = self.model in {m['id'] for m in data.get('data',[])}
                return {'ready':ready,'model':self.model,'engine':data.get('engine','OpenAI-compatible endpoint')}
        except (httpx.HTTPError, ValueError, KeyError):
            return {'ready':False,'model':self.model,'engine':'unavailable'}

    async def generate(self, brief, context, progress):
        start = time.perf_counter()
        first, events, result = None, [], ''
        usage, performance = {}, {}
        payload = {'model':self.model,'messages':messages(brief,context),'stream':True,
                   'temperature':.4,'max_tokens':min(5500,brief.words*(5 if brief.language=='fa' else 2)+400)}
        async with httpx.AsyncClient(timeout=httpx.Timeout(310,connect=5),trust_env=False) as client:
            async with client.stream('POST',self.base+'/chat/completions',json=payload,headers=self.headers) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.startswith('data: '):
                        continue
                    data = line[6:]
                    if data == '[DONE]':
                        break
                    packet = json.loads(data)
                    if packet.get('error'):
                        raise ValueError('خطا در تولید مدل محلی؛ دوباره تلاش کنید.')
                    if packet.get('choices',[{}])[0].get('finish_reason') == 'length':
                        raise ValueError('خروجی به سقف توکن رسید؛ طول کوتاه‌تری انتخاب کنید و دوباره بسازید.')
                    usage = packet.get('usage') or usage
                    performance = packet.get('local_performance') or performance
                    text = packet.get('choices',[{}])[0].get('delta',{}).get('content','')
                    if text:
                        current = time.perf_counter()-start
                        first = current if first is None else first
                        events.append(current)
                        result += text
                        await progress(result)
        if not result.strip():
            raise ValueError('مدل متن قابل استفاده‌ای برنگرداند.')
        return result.strip(), {'e2e_seconds':round(time.perf_counter()-start,3),
            'first_text_seconds':round(first,3) if first is not None else None,
            'text_events':len(events),'event_intervals_seconds':[round(b-a,4) for a,b in zip(events,events[1:])],
            'usage':usage,'local_performance':performance,
            'note':'Text events are not tokenizer tokens. Token timings, if present, come from server generation steps.'}


def draft_export(draft):
    refs = []
    for c in draft['sources']:
        label = '['+c['label']+']'
        link = f"[{c['title']}]({c['url']})" if c['url'] else c['title']
        refs.append(f"{label} {link} — {c['published'] or 'بدون تاریخ'}")
    return draft['markdown']+'\n\n## Sources / منابع\n\n'+'\n\n'.join(refs)+'\n\n> پیش‌نویس تولیدشده با AI؛ تطبیق ادعاها و بررسی اصالت محتوا هنوز نیازمند بازبینی است.\n'


def create_app(db_path=None, model=None):
    model = model or LocalModel()
    tasks = {}

    @asynccontextmanager
    async def lifespan(app):
        app.state.store = Store(db_path or os.environ.get('STUDIO_DB',str(ROOT/'.data/studio.sqlite')))
        app.state.store.recover_jobs()
        yield
        for task in tasks.values():
            task.cancel()
        await asyncio.gather(*tasks.values(),return_exceptions=True)

    app = FastAPI(title='Fieldnotes Writing Studio',lifespan=lifespan)

    @app.middleware('http')
    async def boundary(request, call_next):
        host = request.url.hostname
        if host not in ('127.0.0.1','localhost','testserver'):
            return JSONResponse({'detail':'این نسخه برای استفاده محلی است.'},status_code=403)
        if request.method in ('POST','PUT','DELETE'):
            origin = request.headers.get('origin')
            if origin and origin != str(request.base_url).rstrip('/'):
                return JSONResponse({'detail':'درخواست باید از خود برنامه ارسال شود.'},status_code=403)
            if request.headers.get('sec-fetch-site') == 'cross-site':
                return JSONResponse({'detail':'درخواست خارجی پذیرفته نیست.'},status_code=403)
            try:
                size = int(request.headers.get('content-length','0'))
            except ValueError:
                return JSONResponse({'detail':'اندازه نامعتبر.'},status_code=400)
            if size > 200000:
                return JSONResponse({'detail':'حجم درخواست بیش از حد مجاز است.'},status_code=413)
            # Check actual streamed bytes too, including chunked requests with no Content-Length.
            total, pieces = 0, []
            async for piece in request.stream():
                total += len(piece)
                if total > 200000:
                    return JSONResponse({'detail':'حجم درخواست بیش از حد مجاز است.'},status_code=413)
                pieces.append(piece)
            request._body = b''.join(pieces)
        response = await call_next(request)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        return response

    @app.get('/')
    def home():
        return FileResponse(ROOT/'studio/static/index.html')

    @app.get('/api/health')
    async def health():
        return await model.health()

    @app.get('/api/references')
    def refs():
        return [{k:v for k,v in r.items() if k!='text'} for r in app.state.store.all('refs')]

    @app.post('/api/references',status_code=201)
    def add_ref(body:Reference):
        if len(app.state.store.all('refs')) >= 100:
            raise HTTPException(409,'حداکثر ۱۰۰ منبع در این نسخه قابل ذخیره است.')
        return app.state.store.put('refs',uuid.uuid4().hex,{**body.model_dump(mode='json'),
            'kind':'user-reference','created':now()})

    @app.post('/api/retrieve')
    def search(body:Brief):
        try:
            return {'sources':prepare(body,app.state.store)}
        except ValueError as e:
            raise HTTPException(422,str(e))

    async def run(key,brief,context):
        store = app.state.store
        job = store.get('jobs',key)
        store.put('jobs',key,{**job,'status':'generating'})
        last = 0
        async def progress(text):
            nonlocal last
            if time.monotonic()-last>.5:
                current = store.get('jobs',key)
                store.put('jobs',key,{**current,'partial':text[-60000:]})
                last = time.monotonic()
        try:
            async with asyncio.timeout(310):
                text,metrics = await model.generate(brief,context,progress)
            review = citation_review(text,context)
            draft = store.put('drafts',key,{'markdown':text,'brief':brief.model_dump(),
                'sources':context,'review':review,'metrics':metrics,'model':model.model,
                'created':now(),'updated':now(),'edited':False})
            store.put('jobs',key,{**store.get('jobs',key),'status':'completed','partial':'','error':'','draft_id':draft['id']})
        except asyncio.CancelledError:
            store.put('jobs',key,{**store.get('jobs',key),'status':'cancelled','partial':'','error':'درخواست متوقف شد.'})
            raise
        except Exception as e:
            if isinstance(e,ValueError):
                error = str(e)
            elif isinstance(e,(httpx.HTTPError, TimeoutError)):
                error = 'ارتباط با مدل برقرار نشد، مدل مشغول است یا زمان تولید تمام شد. وضعیت مدل را بررسی و دوباره تلاش کنید.'
            else:
                error = 'تولید ناموفق بود؛ درخواست را دوباره ایجاد کنید.'
            store.put('jobs',key,{**store.get('jobs',key),'status':'failed','partial':'','error':error})
        finally:
            tasks.pop(key,None)

    @app.post('/api/jobs',status_code=202)
    async def generate(body:Brief):
        if tasks:
            raise HTTPException(409,'یک درخواست در حال اجراست؛ تا پایان آن صبر کنید یا آن را متوقف کنید.')
        try:
            context = prepare(body,app.state.store)
        except ValueError as e:
            raise HTTPException(422,str(e))
        if not (await model.health())['ready']:
            raise HTTPException(503,'مدل تولید متن آماده نیست. سرویس مدل محلی را اجرا کنید.')
        if tasks:
            raise HTTPException(409,'یک درخواست دیگر شروع شده است.')
        key = uuid.uuid4().hex
        job = app.state.store.put('jobs',key,{'status':'queued','created':now(),'partial':'','error':''})
        tasks[key] = asyncio.create_task(run(key,body,context))
        return job

    @app.get('/api/jobs/{key}')
    def job(key:str):
        result=app.state.store.get('jobs',key)
        if not result:
            raise HTTPException(404,'درخواست پیدا نشد.')
        return result

    @app.post('/api/jobs/{key}/cancel')
    async def cancel(key:str):
        if key in tasks:
            task = tasks[key]
            task.cancel()
            await asyncio.gather(task,return_exceptions=True)
            tasks.pop(key,None)
            current=app.state.store.get('jobs',key)
            if current['status']=='queued':
                app.state.store.put('jobs',key,{**current,'status':'cancelled'})
        result=app.state.store.get('jobs',key)
        if not result:
            raise HTTPException(404,'درخواست پیدا نشد.')
        return result

    @app.get('/api/drafts')
    def drafts():
        return [{k:v for k,v in d.items() if k in ('id','brief','created','updated')} for d in app.state.store.all('drafts')]

    @app.get('/api/drafts/{key}')
    def draft(key:str):
        d=app.state.store.get('drafts',key)
        if not d:
            raise HTTPException(404,'پیش‌نویس پیدا نشد.')
        return d

    @app.put('/api/drafts/{key}')
    def edit(key:str,body:Edit):
        d=draft(key)
        try:
            review=citation_review(body.markdown,d['sources'])
        except ValueError as e:
            raise HTTPException(422,str(e))
        return app.state.store.put('drafts',key,{**d,'markdown':body.markdown,'review':review,
            'updated':now(),'edited':True})

    @app.get('/api/drafts/{key}/export')
    def export(key:str,format:str='md'):
        d=draft(key)
        text=draft_export(d)
        if format=='md':
            return Response(text,media_type='text/markdown',headers={'Content-Disposition':f'attachment; filename="draft-{key}.md"'})
        if format!='docx':
            raise HTTPException(422,'قالب باید md یا docx باشد.')
        # Keep source URLs as real hyperlinks; render generated text as literal text, never active HTML.
        doc=Document()
        for paragraph in d['markdown'].split('\n\n'):
            if paragraph.startswith('# '): doc.add_heading(paragraph[2:],0)
            elif paragraph.startswith('## '): doc.add_heading(paragraph[3:],1)
            else: doc.add_paragraph(paragraph)
        doc.add_heading('Sources / منابع',1)
        for c in d['sources']:
            p=doc.add_paragraph('['+c['label']+'] ')
            if c['url']:
                link=OxmlElement('w:hyperlink');link.set(qn('r:id'),p.part.relate_to(c['url'],RT.HYPERLINK,is_external=True))
                run=OxmlElement('w:r');t=OxmlElement('w:t');t.text=c['title'];run.append(t);link.append(run);p._p.append(link)
            else:p.add_run(c['title'])
        doc.add_paragraph('AI-assisted draft. Factual/editorial review and plagiarism clearance pending.')
        stream=BytesIO();doc.save(stream)
        return Response(stream.getvalue(),media_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            headers={'Content-Disposition':f'attachment; filename="draft-{key}.docx"'})

    app.mount('/assets',StaticFiles(directory=ROOT/'studio/static'),name='assets')
    app.mount('/library',StaticFiles(directory=ROOT/'preview',html=True),name='library')
    app.mount('/exports',StaticFiles(directory=ROOT/'exports'),name='exports')
    return app


app=create_app()
