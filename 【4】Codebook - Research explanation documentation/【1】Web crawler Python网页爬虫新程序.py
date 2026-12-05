import asyncio
import json
import time
import random
import os
from curl_cffi import requests
from playwright.async_api import async_playwright
import websockets

class xhs_spider:
    def __init__(self):
        self.note_params = []
        self.note_params_count = 0

        self.headless = False

        self.url = "https://edith.xiaohongshu.com/api/sns/web/v1/feed"

        self.headers = {

        }

        self.cookies = {
        }

        self._pw = None
        self._browser = None
        self._context = None
        self._page = None
        self.logged_in = False

        self._stats = {}

        self.max_comment_depth = 0

        self._ws_server = None
        self._ws_port = 8765
        self._queue = asyncio.Queue()
        self._queue_processor_task = None
        self._ws_active = False

    # ==================== Playwright 浏览器管理 ====================

    async def ensure_browser(self):
        if self._page is None:
            await self._start_browser()
            return
        try:
            await self._page.evaluate("1")
        except Exception:
            print("[浏览器] 页面上下文失效，重启中...")
            await self._restart_browser()

    async def _start_browser(self):
        if self._pw is None:
            self._pw = await async_playwright().start()
        self._context = await self._pw.chromium.launch_persistent_context(
            user_data_dir="./chrome_user_data",
            headless=self.headless,
        )
        with open('./stealth.min.js', 'r') as f:
            await self._context.add_init_script(f.read())
        self._page = await self._context.new_page()

        async def handle_route(route):
            response = await route.fetch()
            js = await response.text()
            js = js.replace(
                '__webpack_require__.ruid="bundler=rspack@1.2.5"',
                '__webpack_require__.ruid="bundler=rspack@1.2.5";window.__webpack_require__=__webpack_require__;'
            )
            await route.fulfill(response=response, body=js)

        await self._page.route("**/bundler-runtime.*.js", handle_route)
        await self._page.goto("https://www.xiaohongshu.com")
        await self._page.wait_for_timeout(4000)

    async def _restart_browser(self):
        print("[浏览器] 正在重启...")
        await self._close_browser()
        await self._start_browser()
        print("[浏览器] 重启完成")

    async def _close_browser(self):
        self._page = None
        try:
            if self._context:
                await self._context.close()
        except Exception:
            pass
        self._context = None

    async def _retry_block(self, label, attempt, retries):
        print(f"[{label}] 第 {attempt + 1}/{retries} 次失败，等待 15s 后重试...")
        await asyncio.sleep(15)
        await self._restart_browser()

    async def _pw_call(self, data, call_expr, retries=3, label=""):
        for attempt in range(retries):
            await self.ensure_browser()
            body_preview = json.dumps(data, ensure_ascii=False)
            if len(body_preview) > 500:
                body_preview = body_preview[:500] + "..."
            print(f"[{label} req] {body_preview}")
            try:
                result = await self._page.evaluate(f"""
                (data) => {call_expr}
                """, data)
                resp_preview = json.dumps(result, ensure_ascii=False)
                if len(resp_preview) > 500:
                    resp_preview = resp_preview[:500] + "..."
                print(f"[{label} resp] {resp_preview}")
                return result
            except Exception as e:
                print(f"[{label}] 第 {attempt + 1}/{retries} 次调用失败: {e}")
                if attempt < retries - 1:
                    await self._retry_block(label, attempt, retries)
                else:
                    raise

    async def _pw_batch_call(self, data_list, call_expr, retries=3, label="", batch_size=50, batch_interval=(2, 3), processor=None):
        results = []
        total = len(data_list)
        for start in range(0, total, batch_size):
            chunk = data_list[start:start + batch_size]
            chunk_result = await self._pw_batch_call_one(chunk, call_expr, retries, label)
            if processor is not None:
                chunk_result = [processor(data, resp) for data, resp in zip(chunk, chunk_result)]
            results.extend(chunk_result)
            if start + batch_size < total:
                wait = random.uniform(*batch_interval)
                print(f"[{label} batch] 批次 {start // batch_size + 1} 完成，等待 {wait:.1f}s 后继续...")
                await asyncio.sleep(wait)
        return results

    async def _pw_batch_call_one(self, data_list, call_expr, retries=3, label=""):
        for attempt in range(retries):
            await self.ensure_browser()
            try:
                body_preview = json.dumps(data_list, ensure_ascii=False)
                if len(body_preview) > 500:
                    body_preview = body_preview[:500] + "..."
                print(f"[{label} batch req x{len(data_list)}] {body_preview}")
                js = f"""
                (dataList) => Promise.all(dataList.map(data => {call_expr}))
                """
                result = await self._page.evaluate(js, data_list)
                resp_preview = json.dumps(result, ensure_ascii=False)
                if len(resp_preview) > 500:
                    resp_preview = resp_preview[:500] + "..."
                print(f"[{label} batch resp x{len(data_list)}] {resp_preview}")
                return result
            except Exception as e:
                print(f"[{label} batch] 第 {attempt + 1}/{retries} 次失败: {e}")
                if attempt < retries - 1:
                    await self._retry_block(label, attempt, retries)
                else:
                    raise

    async def wait_for_login(self):
        print("=" * 60)
        print("  请在打开的浏览器页面中手动登录小红书账号")
        print("  e4（翻页评论）及 e1（搜索）需要登录态")
        print("=" * 60)
        await asyncio.to_thread(input, "登录完成后按 Enter 继续...")
        self.logged_in = True
        print("[登录] 继续执行")

    # ==================== 接口方法（Playwright） ====================

    async def search_notes(self, keyword, page=1, page_size=20, search_id="", sort="general", note_type=0):
        await asyncio.sleep(3)
        if not self.logged_in:
            await self.wait_for_login()
        data = self._search_request_data(keyword, page, search_id, page_size, sort, note_type)
        return await self._pw_call(data, """
            window.__webpack_require__(52867).i1(data).then(r => { window.__r1__ = r; return r; })
        """, label="e1")

    def _search_request_data(self, keyword, page, search_id, page_size=20, sort="general", note_type=0):
        return {
            "keyword": keyword,
            "page": page,
            "pageSize": page_size,
            "searchId": search_id,
            "sort": sort,
            "noteType": note_type,
            "extFlags": [],
            "geo": "",
            "imageFormats": ["jpg", "webp", "avif"],
            "messageId": "sending",
            "sessionId": "f81e8c4b-a389-4ef4-85d9-e052743b7a0b"
        }

    async def get_note_info(self, note_id, xsec_token):
        await asyncio.sleep(3)
        data = {
            "sourceNoteId": note_id,
            "imageFormats": ["jpg", "webp", "avif"],
            "extra": {"needBodyTopic": "1"},
            "xsecSource": "pc_feed",
            "xsecToken": xsec_token,
        }
        return await self._pw_call(data, """
            window.__webpack_require__(25717).an(data).then(r => { window.__r2__ = r; return r; })
        """, label="e2")

    async def get_comments_first_page(self, note_id, xsec_token):
        await asyncio.sleep(3)
        data = {
            "params": {
                "noteId": note_id,
                "cursor": "",
                "topCommentId": "",
                "imageFormats": "jpg,webp,avif",
                "xsecToken": xsec_token,
            },
            "summary": "web-查询一级评论列表",
        }
        return await self._pw_call(data, """
            window.__webpack_require__(25717).S9(data).then(r => { window.__r3__ = r; return r; })
        """, label="e3")

    async def get_comments_more(self, note_id, xsec_token, cursor):
        await asyncio.sleep(3)
        if not self.logged_in:
            await self.wait_for_login()
        data = {
            "params": {
                "noteId": note_id,
                "cursor": cursor,
                "topCommentId": "",
                "imageFormats": "jpg,webp,avif",
                "xsecToken": xsec_token,
            },
            "summary": "web-查询一级评论列表",
        }
        return await self._pw_call(data, """
            window.__webpack_require__(25717).S9(data).then(r => { window.__r4__ = r; return r; })
        """, label="e4")

    # ==================== 接口方法（curl_cffi 直连） ====================

    def get_note_info_http(self):
        os.makedirs('./data/note_info/', exist_ok=True)
        for i in range(len(self.note_params)):
            json_data = {
                "source_note_id": "",
                "image_formats": ["jpg", "webp", "avif"],
                "extra": {"need_body_topic": "1"},
                "xsec_source": "pc_feed",
                "xsec_token": "",
            }
            keyword = self.note_params[i][0]
            id = self.note_params[i][1]
            xsec_token = self.note_params[i][2]
            json_data['source_note_id'] = id
            json_data['xsec_token'] = xsec_token

            response = requests.request(
                "POST",
                self.url,
                headers=self.headers,
                cookies=self.cookies,
                impersonate='chrome120',
                json=json_data,
            )
            now = time.time()
            if not json.loads(response.text)['data']:
                print(f'{now} note信息 {keyword} {id} {xsec_token} 获取失败')
            else:
                print(f'{now} note信息 {keyword} {id} {xsec_token} 写入')
                with open(f'./data/note_info/{now}_{keyword}_{id}.json', 'w+', encoding='utf-8') as f:
                    f.write(response.text)
            time.sleep(random.uniform(0, 2))

    # ==================== 数据加载 ====================

    def _extract_items(self, data, debug_label=""):
        items = []
        if isinstance(data, dict):
            for key, val in data.items():
                if isinstance(val, list):
                    for v in val:
                        if isinstance(v, dict) and (v.get('id') or v.get('note_id')) and (v.get('xsec_token') or v.get('xsecToken')):
                            items.append(v)
                    if not items:
                        for v in val:
                            if isinstance(v, dict):
                                sub = self._extract_items(v)
                                if sub:
                                    items.extend(sub)
                                    break
                elif isinstance(val, dict):
                    sub = self._extract_items(val)
                    if sub:
                        items = sub
                        break
            if not items and debug_label:
                top_keys = list(data.keys())
                print(f"  [debug {debug_label}] top keys: {top_keys}")
                for k in top_keys:
                    v = data[k]
                    if isinstance(v, dict):
                        print(f"    {k}: dict keys={list(v.keys())}")
                    elif isinstance(v, list) and len(v) > 0:
                        print(f"    {k}: list[{len(v)}], first={type(v[0]).__name__}")
                        if isinstance(v[0], dict):
                            print(f"      first keys={list(v[0].keys())}")
                    else:
                        print(f"    {k}: {type(v).__name__}={str(v)[:60]}")
        elif isinstance(data, list):
            for entry in data:
                items.extend(self._extract_items(entry, debug_label))
        return items

    def _extract_notes(self, data, response):
        keyword = ""
        if isinstance(data, dict):
            keyword = data.get("keyword", "")
        notes = []
        for item in self._extract_items(response):
            model_type = item.get('modelType', item.get('model_type', 'note'))
            id = item.get('id') or item.get('note_id') or ''
            xsec_token = item.get('xsecToken') or item.get('xsec_token') or ''
            if model_type == 'note' and id and xsec_token:
                notes.append((keyword, id, xsec_token))
        return notes

    def _add_notes(self, notes):
        for kw, nid, tok in notes:
            self.note_params.append((kw, nid, tok))
            self.note_params_count += 1

    def init_sniff_result(self):
        try:
            with open('sniff_result.json', 'r', encoding='utf-8') as f:
                data = json.load(f)
        except (FileNotFoundError, json.JSONDecodeError) as e:
            print(f"加载 sniff_result.json 失败: {e}")
            return
        for entry in data:
            keyword = entry.get('body', {}).get('keyword', '')
            response = entry.get('response', entry)
            print(keyword)
            notes = self._extract_notes({"keyword": keyword}, response)
            self._add_notes(notes)

    async def init_search_dir(self):
        import glob
        files = sorted(glob.glob('data/search/*.json'))
        if not files:
            print("data/search/ 目录没有 JSON 文件")
            return
        print("可用文件:")
        for i, fp in enumerate(files, 1):
            print(f"  [{i}] {os.path.basename(fp)}")
        sel = (await asyncio.to_thread(input, "选择文件（逗号分隔，或 all）: ")).strip()
        selected = []
        if sel.lower() == 'all':
            selected = files
        else:
            for part in sel.split(','):
                part = part.strip()
                if part.isdigit():
                    idx = int(part) - 1
                    if 0 <= idx < len(files):
                        selected.append(files[idx])
                    else:
                        print(f"跳过无效序号: {part}")
        if not selected:
            print("未选择任何文件")
            return
        for fp in selected:
            try:
                with open(fp, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            except (json.JSONDecodeError, Exception) as e:
                print(f"跳过 {fp}: {e}")
                continue
            content = data.get("response", data)
            items = self._extract_items(content, debug_label=os.path.basename(fp))
            if not items:
                print(f"{fp}: 无有效数据（试试选 3 打开浏览器确认搜索返回结构）")
                continue
            kw = data.get("body", {}).get("keyword", "") or data.get("keyword", "") or ""
            notes = self._extract_notes({"keyword": kw}, content)
            for _, id, xsec_token in notes:
                print(id, xsec_token, "note")
            self._add_notes(notes)
            print(f"{os.path.basename(fp)}: {len(items)} 条")

    # ==================== 数据保存 ====================

    def _save_json(self, directory, prefix, data):
        os.makedirs(directory, exist_ok=True)
        filename = f"{directory}/{int(time.time() * 1000)}_{prefix}.json"
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print(f"[保存] {filename}")

    # ==================== WebSocket 接收浏览器数据 ====================

    def _ws_script(self):
        port = self._ws_port
        return f'''// 粘贴到浏览器控制台后，搜索会自动发送数据到 Python
(function () {{
  window.__SN__ = [];
  const KEYWORD = '/api/sns/web/v2/search/notes';

  function parseURL(url) {{
    try {{ const u = new URL(url, location.origin); const p = {{}}; u.searchParams.forEach((v,k)=>p[k]=v); return p; }} catch(e) {{ return {{}}; }}
  }}
  function clone(o) {{ try {{ return JSON.parse(JSON.stringify(o)); }} catch(e) {{ return o; }} }}

  function push(type, url, body, resp) {{
    const r = {{ type, url, params: parseURL(url), body, response: resp, time: Date.now() }};
    window.__SN__.push(r);
    if (window.__ws && window.__ws.readyState === WebSocket.OPEN)
      window.__ws.send(JSON.stringify(r));
  }}

  // fetch
  const _f = window.fetch;
  window.fetch = async function(...a) {{
    const u = typeof a[0]==='string' ? a[0] : a[0]?.url||'';
    let b = null;
    if (a[1]?.body) {{
      try {{ b = JSON.parse(a[1].body); }} catch(e) {{ b = a[1].body; }}
    }}
    const r = await _f.apply(this, a);
    if (u.includes(KEYWORD)) {{
      try {{ const j = await r.clone().json(); push('fetch', u, b, j); }} catch(e) {{ push('fetch', u, b, null); }}
    }}
    return r;
  }};

  // xhr
  const _o = XMLHttpRequest.prototype.open;
  XMLHttpRequest.prototype.open = function(m, u) {{ this._u = u; this._b = null; return _o.apply(this, arguments); }};
  const _s = XMLHttpRequest.prototype.send;
  XMLHttpRequest.prototype.send = function(b) {{
    if (this._u?.includes(KEYWORD)) {{
      if (b) {{ try {{ this._b = JSON.parse(b); }} catch(e) {{ this._b = b; }} }}
      this.addEventListener('load', function() {{
        try {{ push('xhr', this._u, this._b, JSON.parse(this.responseText)); }} catch(e) {{ push('xhr', this._u, this._b, null); }}
      }});
    }}
    return _s.apply(this, arguments);
  }};

  // ws
  (function ws() {{
    window.__ws = new WebSocket('ws://localhost:{port}/');
    window.__ws.onopen = () => console.log('[WS] ✅ 已连接');
    window.__ws.onclose = () => {{ console.log('[WS] ⚠️ 断开 3s 重连'); setTimeout(ws, 3000); }};
  }})();

  window.sendSN = function() {{
    const d = clone(window.__SN__);
    if (window.__ws?.readyState === WebSocket.OPEN) {{
      window.__ws.send(JSON.stringify({{ type:'batch', data:d }}));
      console.log('[WS] ✅ 发送', d.length, '条');
    }}
  }};

  console.log('[WS] ✅ 拦截器已注入 → localhost:{port}');
  console.log('  搜索后数据自动发送，也可手动执行 sendSN()');
}})();'''

    async def _ws_handler(self, ws):
        print(f"[WS] 浏览器已连接（{ws.remote_address}）")
        try:
            async for msg in ws:
                try:
                    data = json.loads(msg)
                    records = data.get('data', []) if data.get('type') == 'batch' else [data]
                    for rec in records:
                        body = rec.get('body') or rec.get('params', {})
                        kw = body.get('keyword', '') if isinstance(body, dict) else ''
                        resp = rec.get('response', {})
                        if isinstance(resp, dict):
                            notes = self._extract_notes({"keyword": kw}, resp)
                            for _, nid, tok in notes:
                                self.note_params.append((kw, nid, tok))
                                self.note_params_count = len(self.note_params)
                                await self._queue.put((kw, nid, tok))
                                print(f"[WS] 入队: {kw} | {nid} | {tok}")
                    await ws.send(json.dumps({"ok": True, "qsize": self._queue.qsize()}))
                except Exception as e:
                    print(f"[WS] 处理异常: {e}")
        finally:
            print(f"[WS] 浏览器已断开（{ws.remote_address}）")

    async def _start_ws(self):
        self._ws_server = await websockets.serve(self._ws_handler, "localhost", self._ws_port)
        self._ws_active = True
        print(f"[WS] 服务端已启动 ws://localhost:{self._ws_port}")
        print(f"[WS] 将以下脚本粘贴到浏览器控制台:")
        print("=" * 60)
        print(self._ws_script())
        print("=" * 60)
        with open('inject_with_ws.js', 'w', encoding='utf-8') as f:
            f.write(self._ws_script())
        print("[WS] 脚本已另存为 inject_with_ws.js")

        async def _auto_process():
            while self._ws_active or not self._queue.empty():
                batch = []
                try:
                    batch.append(await asyncio.wait_for(self._queue.get(), timeout=3))
                except asyncio.TimeoutError:
                    continue
                while not self._queue.empty():
                    batch.append(self._queue.get_nowait())
                if not batch:
                    continue

                e2_data, e3_data = [], []
                for kw, nid, tok in batch:
                    e2_data.append({"sourceNoteId": nid, "imageFormats": ["jpg", "webp", "avif"], "extra": {"needBodyTopic": "1"}, "xsecSource": "pc_feed", "xsecToken": tok})
                    e3_data.append({"params": {"noteId": nid, "cursor": "", "topCommentId": "", "imageFormats": "jpg,webp,avif", "xsecToken": tok}, "summary": "web-查询一级评论列表"})

                e2r = await self._pw_batch_call(e2_data, "window.__webpack_require__(25717).an(data)", label="qe2")
                e3r = await self._pw_batch_call(e3_data, "window.__webpack_require__(25717).S9(data)", label="qe3")

                for i, (kw, nid, tok) in enumerate(batch):
                    r2 = e2r[i] if i < len(e2r) else None
                    if r2 and r2.get("items"):
                        self._save_json("data/note_info", f"{kw}_{nid}", r2)
                    r3 = e3r[i] if i < len(e3r) else None
                    if r3 and r3.get("comments"):
                        self._save_json("data/comments", f"{kw}_{nid}_p1", r3)
                    cursor = self._get_comment_cursor(r3) or ""
                    if cursor and self._depth_ok(1):
                        try:
                            more = await self.get_comments_more(nid, tok, cursor)
                            self._save_json("data/comments", f"{kw}_{nid}_p2", more)
                            pg = 3
                            depth = 2
                            cursor = self._get_comment_cursor(more)
                            while cursor and self._depth_ok(depth):
                                await asyncio.sleep(random.uniform(0.5, 1.5))
                                more = await self.get_comments_more(nid, tok, cursor)
                                self._save_json("data/comments", f"{kw}_{nid}_p{pg}", more)
                                cursor = self._get_comment_cursor(more)
                                pg += 1
                                depth += 1
                        except Exception as e:
                            print(f"[队列] e4翻页失败 {nid}: {e}")
                    self._queue.task_done()
                print(f"[队列] batch完成 {len(batch)}条")
            print("[队列] 处理器已停止")

        self._queue_processor_task = asyncio.create_task(_auto_process())

    async def _stop_ws(self):
        self._ws_active = False
        if self._queue_processor_task:
            self._queue_processor_task.cancel()
            self._queue_processor_task = None
        if self._ws_server:
            self._ws_server.close()
            await self._ws_server.wait_closed()
            self._ws_server = None
        print("[WS] 已停止")

    # ==================== 笔记/评论（并发） ====================

    def _stats_summary(self, label):
        s = self._stats.get(label, {})
        ok = s.get("ok", 0)
        fail = s.get("fail", 0)
        cost = s.get("cost", 0)
        total = ok + fail
        avg = f"{cost / ok:.1f}s" if ok else "-"
        print(f"\n  [{label}] 完成 {ok}/{total} | 耗时 {cost:.1f}s | 平均 {avg}")

    async def _note_info_concurrent(self):
        t0 = time.time()
        data_list = []
        for keyword, note_id, xsec_token in self.note_params:
            data_list.append({
                "sourceNoteId": note_id,
                "imageFormats": ["jpg", "webp", "avif"],
                "extra": {"needBodyTopic": "1"},
                "xsecSource": "pc_feed",
                "xsecToken": xsec_token,
            })
        results = await self._pw_batch_call(data_list, "window.__webpack_require__(25717).an(data)", label="e2")
        ok = fail = 0
        for idx, (keyword, note_id, xsec_token) in enumerate(self.note_params):
            r = results[idx] if idx < len(results) else None
            if r and r.get("items"):
                self._save_json("data/note_info", f"{keyword}_{note_id}", r)
                ok += 1
            else:
                print(f"  [e2] 失败: {keyword} | {note_id} | {xsec_token}")
                fail += 1
        self._stats["e2"] = {"ok": ok, "fail": fail, "cost": time.time() - t0}
        self._stats_summary("e2")

    def _depth_ok(self, depth):
        return self.max_comment_depth < 0 or depth <= self.max_comment_depth

    def _get_comment_cursor(self, r):
        if not isinstance(r, dict):
            return ""
        cursor = r.get("cursor", "")
        if not cursor and isinstance(r.get("data"), dict):
            cursor = r["data"].get("cursor", "")
        return cursor

    async def _comments_concurrent(self):
        t0 = time.time()
        data_list = []
        for keyword, note_id, xsec_token in self.note_params:
            data_list.append({
                "params": {
                    "noteId": note_id,
                    "cursor": "",
                    "topCommentId": "",
                    "imageFormats": "jpg,webp,avif",
                    "xsecToken": xsec_token,
                },
                "summary": "web-查询一级评论列表",
            })
        e3r = await self._pw_batch_call(data_list, "window.__webpack_require__(25717).S9(data)", label="e3")

        cursors = {}
        for idx, (keyword, note_id, xsec_token) in enumerate(self.note_params):
            r = e3r[idx] if idx < len(e3r) else None
            if r and r.get("comments"):
                self._save_json("data/comments", f"{keyword}_{note_id}_p1", r)
            else:
                print(f"  [e3] 失败: {keyword} | {note_id} | {xsec_token}")
            cursor = self._get_comment_cursor(r)
            if cursor:
                cursors[idx] = cursor

        if cursors and self._depth_ok(1):
            if not self.logged_in:
                await self.wait_for_login()
            e4_data = []
            e4_map = []
            for idx, c in cursors.items():
                keyword, note_id, xsec_token = self.note_params[idx]
                e4_data.append({
                    "params": {"noteId": note_id, "cursor": c, "topCommentId": "", "imageFormats": "jpg,webp,avif", "xsecToken": xsec_token},
                    "summary": "web-查询一级评论列表",
                })
                e4_map.append(idx)
            e4r = await self._pw_batch_call(e4_data, "window.__webpack_require__(25717).S9(data)", label="e4-p2")
            for pos, idx in enumerate(e4_map):
                keyword, note_id, xsec_token = self.note_params[idx]
                r = e4r[pos] if pos < len(e4r) else None
                if r and r.get("comments"):
                    self._save_json("data/comments", f"{keyword}_{note_id}_p2", r)
                    pg = 3
                    depth = 2
                    cursor = self._get_comment_cursor(r)
                    while cursor and self._depth_ok(depth):
                        await asyncio.sleep(random.uniform(0.5, 1.5))
                        r = await self.get_comments_more(note_id, xsec_token, cursor)
                        self._save_json("data/comments", f"{keyword}_{note_id}_p{pg}", r)
                        cursor = self._get_comment_cursor(r)
                        pg += 1
                        depth += 1
                    print(f"  [e4] {keyword} | {note_id} 共 {pg-1} 页 (depth={self.max_comment_depth})")
                else:
                    print(f"  [e4] 翻页失败: {keyword} | {note_id} | {xsec_token}")
        self._stats["e3+e4"] = {"ok": len(cursors), "fail": len(self.note_params) - len(cursors), "cost": time.time() - t0}
        self._stats_summary("e3+e4")

    # ==================== 笔记/评论（单线程） ====================

    async def _note_info_sequential(self):
        t0 = time.time()
        ok = fail = 0
        for idx, (keyword, note_id, xsec_token) in enumerate(self.note_params):
            print(f"  [{idx+1}/{self.note_params_count}] {keyword} | {note_id}")
            try:
                r = await self.get_note_info(note_id, xsec_token)
                if r and r.get("items"):
                    self._save_json("data/note_info", f"{keyword}_{note_id}", r)
                    ok += 1
                else:
                    print(f"    [e2] 空响应")
                    fail += 1
            except Exception as e:
                print(f"    [e2] 失败: {e}")
                fail += 1
            await asyncio.sleep(random.uniform(0, 2))
        self._stats["e2"] = {"ok": ok, "fail": fail, "cost": time.time() - t0}
        self._stats_summary("e2")

    async def _comments_sequential(self):
        t0 = time.time()
        ok = fail = 0
        for idx, (keyword, note_id, xsec_token) in enumerate(self.note_params):
            print(f"  [{idx+1}/{self.note_params_count}] {keyword} | {note_id}")
            try:
                r = await self.get_comments_first_page(note_id, xsec_token)
                if r and r.get("comments"):
                    self._save_json("data/comments", f"{keyword}_{note_id}_p1", r)
                else:
                    print(f"    [e3] 空响应")
                    fail += 1
                    continue
                cursor = self._get_comment_cursor(r)
                if not cursor or self.max_comment_depth == 0:
                    ok += 1
                    continue
                if not self.logged_in:
                    await self.wait_for_login()
                pg = 2
                depth = 1
                while cursor and self._depth_ok(depth):
                    r = await self.get_comments_more(note_id, xsec_token, cursor)
                    self._save_json("data/comments", f"{keyword}_{note_id}_p{pg}", r)
                    pg += 1
                    cursor = self._get_comment_cursor(r)
                    if cursor and self._depth_ok(depth + 1):
                        await asyncio.sleep(random.uniform(0.5, 1.5))
                    depth += 1
                ok += 1
                print(f"    [e3+e4] 共 {pg-1} 页 (depth={self.max_comment_depth})")
            except Exception as e:
                print(f"    [评论] 失败: {e}")
                fail += 1
        self._stats["e3+e4"] = {"ok": ok, "fail": fail, "cost": time.time() - t0}
        self._stats_summary("e3+e4")

    async def _search_menu(self):
        keyword = (await asyncio.to_thread(input, "请输入搜索关键词: ")).strip()
        if not keyword:
            return
        pages_input = (await asyncio.to_thread(input, "请输入页码 (如 1, 1-5, 或 1,3,5): ")).strip()
        if not pages_input:
            return
        pages = []
        for part in pages_input.replace('，', ',').split(','):
            part = part.strip()
            if '-' in part:
                try:
                    a, b = part.split('-', 1)
                    start, end = int(a.strip()), int(b.strip())
                    pages.extend(range(start, end + 1))
                except ValueError:
                    print(f"跳过无效范围: {part}")
            else:
                try:
                    pages.append(int(part))
                except ValueError:
                    print(f"跳过无效页码: {part}")
        if not pages:
            print("未指定有效页码")
            return
        pages = sorted(set(pages))
        import uuid
        search_id = str(uuid.uuid4()).replace("-", "")[:20]
        for page in pages:
            try:
                await asyncio.sleep(random.uniform(0, 2))
                result = await self.search_notes(keyword, page=page, search_id=search_id)
                wrapped = {"body": {"keyword": keyword}, "response": result}
                self._save_json("data/search", f"search_{keyword}_p{page}", wrapped)
                items = self._extract_items(result)
                print(f"第 {page} 页: {len(items)} 条结果")
                notes = self._extract_notes({"keyword": keyword}, result)
                self._add_notes(notes)
                has_more = result.get("has_more", False) if isinstance(result, dict) else False
                if not has_more:
                    print("  (已无更多结果)")
            except Exception as e:
                print(f"第 {page} 页搜索失败: {e}")

    async def _search_batch_menu(self):
        keywords_input = (await asyncio.to_thread(input, "请输入关键词（逗号分隔）: ")).strip()
        if not keywords_input:
            return
        keywords = [k.strip() for k in keywords_input.replace('，', ',').split(',') if k.strip()]
        if not keywords:
            return
        pages_input = (await asyncio.to_thread(input, "请输入页码 (如 1, 1-5, 或 1,3,5): ")).strip()
        if not pages_input:
            return
        pages = []
        for part in pages_input.replace('，', ',').split(','):
            part = part.strip()
            if '-' in part:
                try:
                    a, b = part.split('-', 1)
                    pages.extend(range(int(a.strip()), int(b.strip()) + 1))
                except ValueError:
                    print(f"跳过无效范围: {part}")
            else:
                try:
                    pages.append(int(part))
                except ValueError:
                    print(f"跳过无效页码: {part}")
        if not pages:
            print("未指定有效页码")
            return
        pages = sorted(set(pages))
        import uuid
        search_ids = {kw: str(uuid.uuid4()).replace("-", "")[:20] for kw in keywords}
        data_list = []
        meta = []
        for kw in keywords:
            for page in pages:
                data_list.append(self._search_request_data(kw, page, search_ids[kw]))
                meta.append((kw, page))
        if not self.logged_in:
            await self.wait_for_login()
        print(f"[e1-batch] 共 {len(data_list)} 个搜索请求（{len(keywords)} 关键词 x {len(pages)} 页）")
        processed = await self._pw_batch_call(data_list, """
            window.__webpack_require__(52867).i1(data).then(r => { window.__r1__ = r; return r; })
        """, label="e1-batch", processor=lambda data, resp: (data, resp))
        for (kw, page), (data, resp) in zip(meta, processed):
            if not isinstance(resp, dict):
                print(f"  [e1-batch] 失败: {kw} | p{page} | {resp}")
                continue
            self._save_json("data/search", f"search_{kw}_p{page}", {"body": {"keyword": kw}, "response": resp})
            notes = self._extract_notes(data, resp)
            self._add_notes(notes)
            print(f"  {kw} p{page}: {len(notes)} 条笔记")

    # ==================== 全自动运行（旧run） ====================

    async def test_run(self):
        t0 = time.time()
        self.init_sniff_result()
        print(f"\n共 {self.note_params_count} 条笔记待处理")
        await self._note_info_concurrent()
        await self._comments_concurrent()
        total = time.time() - t0
        print(f"\n{'=' * 40}")
        print(f"  全部完成 | 总耗时 {total:.1f}s")
        for k in ("e2", "e3+e4"):
            s = self._stats.get(k)
            if s:
                print(f"  {k}: {s['ok']}/{s['ok'] + s['fail']} | {s['cost']:.1f}s")
        print(f"{'=' * 40}")

    # ==================== 交互面板 ====================

    async def run(self):
        while True:
            print("\n" + "=" * 50)
            print("  免责声明-不能完全绕过风控的检测，希望用户能关爱自己的小红书账号，以及，不要将此爬虫工具用于商业用途，仅用作学习和研究")
            print("  小红书爬虫 - 功能面板")
            print("=" * 50)
            print("  [1]  加载 sniff_result.json （废弃方案）")
            print("  [2]  加载 data/search/ 目录")
            print("  [3]  打开浏览器（手动操作/登录）")
            print("  [4]  笔记信息 e2（并发）（可以不用登录使用，但是效率堪忧）")
            print("  [5]  评论 e3+e4（并发，需登录）")
            print("  [6]  笔记信息 e2（单线程）（可以不用登录使用，但是效率堪忧）")
            print("  [7]  评论 e3+e4（单线程，需登录）")
            print("  [8]  搜索笔记 e1（需登录）")
            print("  [9]  全自动运行 test_run")
            print("  [10] curl_cffi 直连（备选）")
            ws_status = "运行中" if self._ws_active else "未启动"
            print(f"  [11] 启动/停止 WebSocket（{ws_status}）（也是废弃方案）")
            print(f"  [12] 设置评论翻页深度（当前: {'max' if self.max_comment_depth < 0 else self.max_comment_depth}）")
            print("  [13] 批量搜索笔记 e1（多关键词 x 多页）")
            print("  [0]  退出")
            print("=" * 50)

            choice = (await asyncio.to_thread(input, "请选择: ")).strip()

            try:
                if choice == '1':
                    self.init_sniff_result()
                    print(f"已加载 {self.note_params_count} 条笔记")
                elif choice == '2':
                    await self.init_search_dir()
                    print(f"已加载 {self.note_params_count} 条笔记")
                elif choice == '3':
                    await self.ensure_browser()
                    print("浏览器已打开，可手动操作。完成后回到终端继续")
                elif choice == '4':
                    if not self.note_params:
                        print("请先加载数据")
                        continue
                    await self._note_info_concurrent()
                elif choice == '5':
                    if not self.note_params:
                        print("请先加载数据")
                        continue
                    await self._comments_concurrent()
                elif choice == '6':
                    if not self.note_params:
                        print("请先加载数据")
                        continue
                    await self._note_info_sequential()
                elif choice == '7':
                    if not self.note_params:
                        print("请先加载数据")
                        continue
                    await self._comments_sequential()
                elif choice == '8':
                    await self._search_menu()
                elif choice == '9':
                    await self.test_run()
                elif choice == '10':
                    if not self.note_params:
                        print("请先加载数据")
                        continue
                    self.get_note_info_http()
                elif choice == '11':
                    if self._ws_active:
                        await self._stop_ws()
                    else:
                        await self._start_ws()
                elif choice == '12':
                    cur = "max" if self.max_comment_depth < 0 else self.max_comment_depth
                    val = (await asyncio.to_thread(input, f"请输入翻页深度 (当前: {cur}, 0=仅首页, max/-1=不限): ")).strip()
                    if val.lower() in ('max', '-1', '不限', '全部'):
                        self.max_comment_depth = -1
                        print("评论翻页深度已设置为: max（有多少爬多少）")
                    elif val.isdigit():
                        self.max_comment_depth = int(val)
                        print(f"评论翻页深度已设置为: {self.max_comment_depth}")
                    else:
                        print("无效输入，保持原值")
                elif choice == '13':
                    await self._search_batch_menu()
                elif choice == '0':
                    print("退出")
                    break
                else:
                    print("无效选择")
            except Exception as e:
                print(f"操作异常: {e}")

        await self.close()

    async def close(self):
        await self._stop_ws()
        await self._close_browser()
        if self._pw:
            await self._pw.stop()


async def main():
    spider = xhs_spider()
    try:
        await spider.run()
    finally:
        await spider.close()


if __name__ == '__main__':
    asyncio.run(main())