"""公開版網頁:Housing- 的 docs/ → 這個儲存庫(index.html、pipeline.html 和建案資料)
房市內容全部保留,只拿掉買賣燈、什麼時候買、股票回測;公司財務資料(EPS、本益比、營收、股利)保留;股價和 K 線不放。
來源改版後找不到要拿掉的東西,或結果裡還有推薦買賣的字句,就直接報錯、什麼都不輸出。"""
import glob, json, os, re, shutil, sys

BAN = r"營建股|6/6|Z-score|lamp\.json|何時買|何時賣|分批買|亮燈就|停損|停利|買進滿|出現訊號|抱一年"
BAN2 = r"買點|回測|勝率|賺賠比|便宜|加碼|獲利了結|K 線|疊加股價|前一天收"                         # 完工建案頁再多檢查這些(首頁的回測是房價,不是股票)
NEWS = r"看好|爆料|股價|K線|注意股|目標價|買進|喊買|賣出|加碼|評等|存股|必買|飆股|漲停|抄底|布局|佈局|搶進"          # 個股新聞標題有這些字就不列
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


SRC = ("<div id=srcs style='max-width:960px;box-sizing:border-box;margin:16px auto;background:#f7f7f5;border:1px solid #d8d8d2;border-radius:12px;padding:10px 14px;font-size:13px;line-height:1.7;color:#444'>"
       "<b style='font-size:14.5px'>📋 網站使用及資料聲明</b><ol style='margin:6px 0 8px;padding-left:20px'>"
       "<li>本網站為個人房市資訊整理及研究平台,內容僅供資訊交流、統計分析及研究參考,不構成任何購屋、投資、交易或不動產仲介建議,也不推薦買賣任何股票。</li>"
       "<li>本網站資料來自政府公開資訊、公司公告、媒體報導及其他公開統計來源,並經自行整理、計算及分析。各資料之更新時間、統計口徑及完整性可能有所差異,實際內容應以原始資料提供單位公告為準。</li>"
       "<li>本網站自行製作之圖表、分析文字及版面編排,依法受著作權保護,未經同意請勿大量重製、散布或作為商業用途。政府開放資料、OpenStreetMap 資料及其他第三方資料不在此限,依其原授權條款利用。</li>"
       "<li>第三方資料、商標及其他著作之權利仍歸原權利人所有。本網站之引用及展示,不代表與原資料提供者、建商或相關企業具有合作或背書關係。</li>"
       "<li>歷史統計及回測結果僅反映特定資料與計算條件下的結果,不代表未來房價走勢或投資報酬保證。完工時程、淨利及 EPS 換算為估算值,可能與實際結果不同。</li>"
       "<li>如資料提供者或權利人認為本站內容有誤或涉及權利爭議,請到 <a href='https://github.com/yopoyuan-star/tw-house/issues' target=_blank rel=noopener>這裡留言通知</a>,本網站將儘速查核並處理。</li></ol>"
       "<b>📚 資料來源與授權</b><br>"
       "・政府資料:內政部(實價登錄、住宅價格指數、預售屋備查、統計月報)、各縣市政府(使用執照)、中央銀行。屬政府開放資料者,依<a href='https://data.gov.tw/license' target=_blank rel=noopener>政府資料開放授權條款</a>利用。<br>"
       "・周邊設施和車站位置:<a href='https://www.openstreetmap.org/copyright' target=_blank rel=noopener>© OpenStreetMap 貢獻者</a>,依 ODbL 授權;本站整理後的周邊設施資料檔(near 開頭)同樣以 ODbL 提供。<br>"
       "・公司財務、完工時程:公開資訊觀測站、各公司法說會和媒體報導。<br>"
       "・其他數據:信義房價指數、國泰房地產指數、591 新建案、房仲全聯會。<br>"
       "・新聞只列標題、來源和連結,內容權利屬原媒體。</div>")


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
    vis = re.sub(r"<style.*?</style>", "", page.replace(SRC, ""), flags=re.S)        # 固定的聲明文字不檢查
    bad = sorted({m.group() + "…" + vis[max(0, m.start() - 12):m.end() + 12].replace("\n", " ") for m in re.finditer(ban, vis)})
    if name.endswith(".html") and "免責聲明" not in vis: raise ValueError(f"{name} 沒有免責聲明,這次不輸出")
    if bad: raise ValueError(f"{name} 還有推薦買賣的內容,這次不輸出: {bad[:6]}")
    return page


def house(src):
    h = re.sub(r"<!--ntc-->.*?<!--/ntc-->", "", open(src, encoding="utf-8").read(), flags=re.S); k = h.rindex("<script"); body, js = h[:k], h[k:]
    body, _ = _lamps(body)
    D, a, b = _json_at(js, "const D="); js = js[:a] + JS(D) + js[b:]
    page = _head(body + SRC + js, "台灣房市儀表板")
    return _check("index.html", page)


def pipeline(src):
    """財務資料(EPS、本益比、營收、股利、新聞)保留;買賣燈、什麼時候買、回測、便宜/貴的判斷拿掉"""
    h = re.sub(r"<!--ntc-->.*?<!--/ntc-->", "", open(src, encoding="utf-8").read(), flags=re.S); k = h.rindex("<script"); body, js = h[:k], h[k:]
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
    body, js = _noprice(body, js)
    page = _head(body + SRC + js, "即將完工建案資料庫")
    return _check("pipeline.html", page, BAN + "|" + BAN2)


def _noprice(body, js):
    """股價、K 線不放:頁面程式和資料裡的股價都拿掉;本益比、殖利率改用先算好的數字"""
    body = _rep(body, "點名稱看 K 線,點其他地方看細節", "點名稱看公司資料,點其他地方看細節")
    _, a, b = _json_at(js, ",PX="); js = js[:a] + "{}" + js[b:]
    for key in ("const FN=", "const CT="):
        o, a, b = _json_at(js, key)
        for f in (o.values() if isinstance(o, dict) else [x[2] for x in o if x[2]]):
            f.pop("px", None); f.pop("am", None)
        js = js[:a] + JS(o) + js[b:]
    # 表格的股價欄
    a = js.index("const psort="); b = js.index("\n", a)
    js = js[:a] + 'const fpe=(f,e)=>f.pe==null||!(e>0)?null:f.pe*f.ltm/e;' + js[b:]
    js = _rep(js, "SK==6?pv(m.code)??-1:", ""); js = _rep(js, '<th data-q=6"+(SK==6?" class=on":"")+" "+psort+"', "")
    js = _rep(js, "sk(m.code,m.co)+pc(m.code)+", "sk(m.code,m.co)+", 2); js = _rep(js, "<td class=l>合計<td><td>", "<td class=l>合計<td>")
    js = _rep(js, '<th data-k=9"+on(9)+" "+psort+"', ""); js = _rep(js, "EK==8?m.f.px/m.E:EK==9?m.f.px:", "EK==8?fpe(m.f,m.E):")
    js = _rep(js, """(m.f.pe==null||m.f.px/m.E<m.f.pe?"#1b7a3d":"#b35c00")+"'>"+pf(m.f.px/m.E)+"</span><small>"+(m.f.px/m.hi).toFixed(1)+"~"+(m.f.px/m.lo).toFixed(1)+"</small>""",
              """(m.f.pe==null||fpe(m.f,m.E)<m.f.pe?"#1b7a3d":"#b35c00")+"'>"+(m.f.pe==null?"—":pf(fpe(m.f,m.E))+"</span><small>"+fpe(m.f,m.hi).toFixed(1)+"~"+fpe(m.f,m.lo).toFixed(1))+"</small>""")
    js = _rep(js, """現價 "+m.f.px+" ÷ "+f2(m.E)+" = <b>"+(m.f.px/m.E).toFixed(1)+" 倍</b>;""", """現價 ÷ "+f2(m.E)+" = <b>"+(m.f.pe==null?"—":fpe(m.f,m.E).toFixed(1)+" 倍")+"</b>;""")
    js = _rep(js, "m.E>0?m.f.px/m.E:null,m.f.px][CK]", "fpe(m.f,m.E)][CK]"); js = _rep(js, '<th"+on(5)+">股價', ""); js = _rep(js, "sk(m.c,m.n)+pc(m.c)+", "sk(m.c,m.n)+")
    js = _rep(js, """(m.f.pe==null||m.f.px/m.E<m.f.pe?"#1b7a3d":"#b35c00")+"'>"+(m.E>0?m.f.px/m.E>=100?"100 以上":(m.f.px/m.E).toFixed(1):"—")""",
              """(m.f.pe==null||fpe(m.f,m.E)<m.f.pe?"#1b7a3d":"#b35c00")+"'>"+(fpe(m.f,m.E)==null?"—":fpe(m.f,m.E)>=100?"100 以上":fpe(m.f,m.E).toFixed(1))""")
    js = _rep(js, '現價 "+m.f.px+"、近四季本益比', "近四季本益比"); js = _rep(js, "股價、財報資料到", "財報資料到")
    # 彈窗的 K 線
    a = js.index("/* 個股彈窗"); b = js.index("*/", a) + 2; js = js[:a] + js[b:]
    a = js.index("let KW=1,KC=null;"); b = js.index("const kf=c=>", a); js = js[:a] + "let KC=null;" + js[b:]
    a = js.index("const mo=k=>{"); b = js.index("function BR(id,L,f)", a); js = js[:a] + js[b:]
    js = _rep(js, "if(!j||!j.k.length)", "if(!j)")
    a = js.index("const k=j.k,a=k[k.length-1]"); b = js.index("M=j.m,", a); js = js[:a] + "const a=[j.ld],f=j.fn||{}," + js[b:]
    a = js.index(""" <span style='font-size:20px'>"+a[4]+"</span>"""); b = js.index("<div class=kg>", a); js = js[:a] + "</h3>" + js[b:]
    a = js.index('+g("一年最高 / 最低"'); b = js.index('+g("近 3 月營收年增"', a); js = js[:a] + js[b:]
    a = js.index('KL();$("kb1").onclick'); b = js.index("PB(j,a);DV(j,a);", a); js = js[:a] + js[b:]
    # 本益比圖:只剩本益比
    js = _rep(js, "pe=e>0?a[4]/e:null", "pe=e>0?(j.fn||{}).pe??null:null"); js = _rep(js, "let PO=1;", "const PO=0;")
    a = js.index("<div class='yt y2' id=pbo>"); b = js.index("<div class=kt id=pbt", a); js = js[:a] + js[b:]
    a = js.index('(x.length>3?" <span'); b = js.index("};say(B.length-1)", a); js = js[:a] + '""' + js[b:]
    a = js.index('$("pbo").firstChild.onclick'); b = js.index("const mv=ev=>", a); js = js[:a] + js[b:]
    # 股利:殖利率先算好
    a = js.index(",sv=e=>e[2]?"); b = js.index(",R=[]", a); js = js[:a] + js[b:]
    js = _rep(js, "sm(e=>e[1]/e[3]*100)", "sm(e=>e[5])"); js = _rep(js, "sm(e=>(ok?e[1]+sv(e):e[1])/e[3]*100)", "sm(e=>e[6])")
    js = _rep(js, "(L.every(e=>e[4])?(cu/a[4]*100).toFixed(2)", "(j.yd!=null?j.yd.toFixed(2)")
    js = _rep(js, "點一列看除權息日期和當時股價", "點一列看除權息日期"); js = _rep(js, '"</b> 前一天收 "+e[3]+" 元:"', '"</b> "')
    left = re.findall(r"\.px\b|\ba\[4\]|\bpc\(|\bpv\(|psort|\bKL\(|stkh_|\bj\.k\b|\bhf\(", js)
    if left: raise ValueError(f"股價程式沒拿乾淨: {set(left)}")
    return body, js


def _company(o):
    """個股資料檔:拿掉日線,本益比歷史只留倍數,殖利率先算好"""
    from datetime import date, timedelta
    k = o.pop("k", None) or []; o.pop("e", None); o.pop("h", None)
    o["ld"] = k[-1][0] if k else str(o.get("d", "")); px = k[-1][4] if k else None
    if o.get("fn"): o["fn"].pop("px", None); o["fn"].pop("am", None)
    if o.get("pb"): o["pb"] = [x[:2] for x in o["pb"]]
    if o.get("dv") is not None:
        d0 = str(date.fromisoformat(o["ld"]) - timedelta(days=365)) if k else "9999"
        L = [e for e in o["dv"] if e[0] > d0]; cu = 0.0
        for i, e in enumerate(L):
            f = 1.0
            for q in L[i:]: f *= 1 + (q[2] or 0) / 10
            cu += e[1] / f if e[4] else 0
        o["yd"] = round(cu / px * 100, 2) if px and all(e[4] for e in L) else None
        V = []
        for e in o["dv"]:
            c, s, p = e[1], e[2] or 0, e[3]
            sv = (p - c) * (1 - 1 / (1 + s / 10)) if s else 0
            V.append([e[0], c, e[2], None, e[4], round(c / p * 100, 3) if p else 0, round((c + (sv if e[4] else 0)) / p * 100, 3) if p else 0])
        o["dv"] = V
    if o.get("nw"): o["nw"] = [x for x in o["nw"] if not re.search(NEWS, str(x[1]))]
    return o


def build(src="_src/docs", out="."):
    P = {"index.html": house(os.path.join(src, "house.html")), "pipeline.html": pipeline(os.path.join(src, "pipeline.html"))}
    F = [os.path.join(src, x) for x in ("case.json", "lic.json", "near.json")] + sorted(glob.glob(os.path.join(src, "near_*.json")))
    S = {os.path.basename(f): JS(_company(json.load(open(f, encoding="utf-8")))) for f in sorted(glob.glob(os.path.join(src, "stk_*.json")))}   # stkh_(舊日線)不放
    for f in F: _check(os.path.basename(f), open(f, encoding="utf-8").read())
    for f in glob.glob(os.path.join(out, "near*.json")) + glob.glob(os.path.join(out, "stk*_*.json")): os.remove(f)
    for n, t in {**P, **S}.items(): open(os.path.join(out, n), "w", encoding="utf-8").write(t)
    for f in F: shutil.copy(f, out)
    print(f"寫出 index.html、pipeline.html、建案資料 {len(F)} 個檔、公司資料 {len(S)} 個檔")


if __name__ == "__main__":
    build(*sys.argv[1:3])
