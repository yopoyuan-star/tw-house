"""公開版網頁:Housing- 的 docs/ → 這個儲存庫(index.html、pipeline.html 和建案資料)
房市內容全部保留,只拿掉買賣燈、什麼時候買、股票回測;公司財務資料(股價、EPS、本益比、K 線、股利)保留。
來源改版後找不到要拿掉的東西,或結果裡還有推薦買賣的字句,就直接報錯、什麼都不輸出。"""
import glob, json, os, re, shutil, sys

BAN = r"營建股|6/6|Z-score|lamp\.json|何時買|何時賣|分批買|亮燈就|停損|停利|買進滿|出現訊號|抱一年"
BAN2 = r"買點|回測|勝率|賺賠比|便宜|加碼|獲利了結"                         # 完工建案頁再多檢查這些(首頁的回測是房價,不是股票)
NEWS = r"注意股|目標價|買進|喊買|賣出|加碼|評等|存股|必買|飆股|漲停|抄底|布局|佈局|搶進"          # 個股新聞標題有這些字就不列
DESC = "全國和各縣市的房價、成交量、房貸利率,加上預售建案、周邊設施和即將完工建案,每月自動更新"
JS = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def _end(h, a):
    t = re.match(r"<(\w+)", h[a:]).group(1); d = 0
    for m in re.finditer(rf"<(/?){t}\b", h[a:]):
        d += -1 if m.group(1) else 1
        if d == 0: return h.index(">", a + m.start()) + 1
    raise ValueError("標籤沒有結尾: " + h[a:a + 60])


def _cut(h, a): return h[:a] + h[_end(h, a):]


def _rep(s, a, b, n=1):
    if s.count(a) != n: raise ValueError(f"來源網頁改版了,找不到(或多於 {n} 個): {a[:70]}")
    return s.replace(a, b)


def _lamps(body):
    """拿掉營建股、建設公司的買賣燈"""
    b0 = body.index("<body"); n = 0
    while True:
        for m in re.finditer(r"<div class=['\"]?alo?\b", body[b0:]):
            a = b0 + m.start(); x = re.sub("<[^>]+>", "", body[a:_end(body, a)])
            if re.search("營建股|建設公司|營造公司|本益比", x): body = _cut(body, a); n += 1; break
        else: return body, n


NOTE = ("<div id=dsc style='max-width:960px;box-sizing:border-box;margin:0 auto 12px;background:#fff8e1;border:2px solid #e0a800;border-radius:12px;padding:10px 14px;font-size:14px;line-height:1.65;color:#4a3b00'>"
        "<b style='font-size:15.5px'>⚠️ 免責聲明</b><br>本網站是個人整理公開資料的心得分享,<b>內容僅供參考,不構成購屋或投資建議,也不推薦買賣任何股票</b>。"
        "資料可能因申報時間、更正或整理方式而有落差,個案價格也會因樓層、坪數不同而有差異,請以主管機關、公開資訊觀測站和建商公告為準。"
        "本網站與網頁中的建案、建商、公司沒有任何合作關係,請自行判斷並承擔風險。</div>")


def _head(h, title):
    if h.count("<body>") != 1: raise ValueError("找不到 <body>,放不了免責聲明")
    h = h.replace("<body>", "<body>" + NOTE, 1)
    t = (f"<title>{title}</title><meta name=description content='{DESC}'><meta property='og:type' content='website'>"
         f"<meta property='og:title' content='{title}'><meta property='og:description' content='{DESC}'>")
    return re.sub(r"<title>.*?</title>", t, h, count=1, flags=re.S)


def _json_at(s, key):
    """把 key 後面的 JSON 取出 → (物件, 開始, 結束)"""
    i = s.index(key) + len(key); o, e = json.JSONDecoder().raw_decode(s[i:]); return o, i, i + e


def _check(name, page, ban=BAN):
    vis = re.sub(r"<style.*?</style>", "", page, flags=re.S)
    bad = sorted({m.group() + "…" + vis[max(0, m.start() - 12):m.end() + 12].replace("\n", " ") for m in re.finditer(ban, vis)})
    if name.endswith(".html") and "免責聲明" not in vis: raise ValueError(f"{name} 沒有免責聲明,這次不輸出")
    if bad: raise ValueError(f"{name} 還有推薦買賣的內容,這次不輸出: {bad[:6]}")
    return page


def house(src):
    h = open(src, encoding="utf-8").read(); k = h.rindex("<script"); body, js = h[:k], h[k:]
    body, _ = _lamps(body)
    D, a, b = _json_at(js, "const D="); js = js[:a] + JS(D) + js[b:]
    page = _head(body + js, "台灣房市儀表板")
    return _check("index.html", page)


def pipeline(src):
    """財務資料(股價、EPS、本益比、K 線、股利、新聞)保留;買賣燈、什麼時候買、回測、便宜/貴的判斷拿掉"""
    h = open(src, encoding="utf-8").read(); k = h.rindex("<script"); body, js = h[:k], h[k:]
    body, _ = _lamps(body)
    body = _cut(body, body.index("<div class=c id=bw>"))
    body = re.sub(r"<style>\.lsr\{.*?</style>", "", body, flags=re.S)
    body = re.sub(r"href=(['\"]?)house\.html\1", 'href="./"', body)
    a = js.index("/* 現在符合回測條件的公司 */"); b = js.index('$("cb").onclick=', a); js = js[:a] + "}\n" + js[b:]
    js = _rep(js, "<b>建設公司本益比低不等於買點</b>,常常是獲利最高峰。", "本益比很低時,常常是獲利最高峰。")
    js = _rep(js, "收盤,股價跟著 6/6 網站的資料更新", "收盤"); js = _rep(js, "<b>本益比估值(和自己近 5 年比)</b>", "<b>本益比(和自己近 5 年比)</b>")
    js = _rep(js, "估值還沒算", "本益比還沒算")
    NM = ["遠低於平均", "低於平均", "接近平均", "高於平均", "遠高於平均"]
    for o, n in zip(["很便宜", "便宜", "合理", "偏高", "非常高"], NM): js = _rep(js, f'["{o}","#', f'["{n}","#')
    js = _rep(js, '["很便宜","便宜","合理(平均)","偏高","非常高"]', JS(NM))
    a = js.index("const T=bd?"); b = js.index("\n", a); js = js[:a] + js[b + 1:]
    a = js.index('+(bd&&l<2?"<div class=dvw>'); b = js.index('\n', a); js = js[:a] + js[b:]
    js = _rep(js, ',換算成股價沒有參考價值,所以只列倍數', ''); js = _rep(js, '<b>"+(wl?"—":x>0?fx(x*e)+" 元":"—")+"</b><small>"+(x>0?x.toFixed(1)+" 倍":"算不出來")+"</small>', '<b>"+(x>0?x.toFixed(1)+" 倍":"—")+"</b>')
    a = js.index("<summary>怎麼看、回測表(點開)</summary>"); b = js.index('</details>"', a)
    js = js[:a] + '<summary>怎麼看(點開)</summary><div>和這家公司自己近 5 年的本益比平均比。低於、高於平均 = 差 1 個標準差,遠低於、遠高於 = 差 2 個。虧損或超過 60 倍的月份不列入("+v.length+" / "+B.length+" 個月可用)。只是和過去比較,不代表股價會漲或跌,也不是投資建議。</div>' + js[b:]
    page = _head(body + js, "即將完工建案資料庫")
    return _check("pipeline.html", page, BAN + "|" + BAN2)


def build(src="_src/docs", out="."):
    P = {"index.html": house(os.path.join(src, "house.html")), "pipeline.html": pipeline(os.path.join(src, "pipeline.html"))}
    F = [os.path.join(src, x) for x in ("case.json", "lic.json", "near.json")] + sorted(glob.glob(os.path.join(src, "near_*.json")))
    S = {}; cut = 0
    for f in sorted(glob.glob(os.path.join(src, "stk*_*.json"))):       # 個股彈窗資料;推薦類的新聞標題不列
        o = json.load(open(f, encoding="utf-8"))
        if o.get("nw"): n = len(o["nw"]); o["nw"] = [x for x in o["nw"] if not re.search(NEWS, str(x[1]))]; cut += n - len(o["nw"])
        S[os.path.basename(f)] = JS(o)
    for f in F: _check(os.path.basename(f), open(f, encoding="utf-8").read())
    for f in glob.glob(os.path.join(out, "near*.json")) + glob.glob(os.path.join(out, "stk*_*.json")): os.remove(f)
    for n, t in {**P, **S}.items(): open(os.path.join(out, n), "w", encoding="utf-8").write(t)
    for f in F: shutil.copy(f, out)
    print(f"寫出 index.html、pipeline.html、建案資料 {len(F)} 個檔、公司資料 {len(S)} 個檔(拿掉推薦類新聞 {cut} 則)")


if __name__ == "__main__":
    build(*sys.argv[1:3])
