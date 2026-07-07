# -*- coding: utf-8 -*-
# AIマルチ分析 - Streamlit + React 18 (streamlit.components.v1.html)
# 仕様書準拠: 黒背景 / ゴールドアクセント / 完全日本語 / モバイルファースト
# 実行: streamlit run app.py

import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(page_title="AIマルチ分析", page_icon="📊", layout="wide",
                   initial_sidebar_state="collapsed")

st.markdown("""
<style>
  #MainMenu, footer, header {visibility: hidden;}
  .block-container {padding: 0 !important; max-width: 100% !important;}
  .stApp {background: #08080B;}
  iframe {border: none !important;}
</style>
""", unsafe_allow_html=True)

HTML = r"""
<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1">
<script src="https://unpkg.com/react@18/umd/react.production.min.js"></script>
<script src="https://unpkg.com/react-dom@18/umd/react-dom.production.min.js"></script>
<script src="https://unpkg.com/@babel/standalone/babel.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+JP:wght@400;500;700;900&family=Shippori+Mincho:wght@600;800&family=IBM+Plex+Mono:wght@400;600&display=swap" rel="stylesheet">
<style>
:root{
  --bg:#08080B; --bg2:#0F0F14; --panel:#13131A; --panel2:#1A1A23;
  --line:#26262F; --gold:#D9B45B; --gold-hi:#F2D488; --gold-dim:#8A7434;
  --tx:#EDEAE2; --tx2:#9B98A0; --tx3:#66646E;
  --buy:#3DD68C; --sell:#F0605D; --wait:#D9B45B;
}
*{box-sizing:border-box; -webkit-tap-highlight-color:transparent;}
html,body{margin:0;padding:0;background:var(--bg);color:var(--tx);
  font-family:'Noto Sans JP',sans-serif;font-size:14px;}
::-webkit-scrollbar{width:0;height:0;}
.mono{font-family:'IBM Plex Mono',monospace;}
.serif{font-family:'Shippori Mincho',serif;}

.app{max-width:520px;margin:0 auto;padding:0 12px 110px;}
.topbar{display:flex;align-items:baseline;justify-content:space-between;
  padding:16px 2px 10px;border-bottom:1px solid var(--line);}
.brand{font-family:'Shippori Mincho',serif;font-weight:800;font-size:19px;letter-spacing:.06em;}
.brand em{color:var(--gold);font-style:normal;}
.topclock{font-family:'IBM Plex Mono',monospace;font-size:11px;color:var(--tx3);}

.tabs{position:fixed;left:0;right:0;bottom:0;z-index:50;background:rgba(10,10,14,.96);
  backdrop-filter:blur(10px);border-top:1px solid var(--line);}
.tabs-in{max-width:520px;margin:0 auto;display:flex;}
.tab{flex:1;padding:10px 0 14px;text-align:center;color:var(--tx3);font-size:10.5px;
  cursor:pointer;border-top:2px solid transparent;transition:color .15s;}
.tab .ic{display:block;font-size:17px;margin-bottom:2px;}
.tab.on{color:var(--gold-hi);border-top-color:var(--gold);}

.card{background:var(--panel);border:1px solid var(--line);border-radius:14px;
  padding:14px;margin-top:12px;}
.card-t{display:flex;align-items:center;gap:8px;font-weight:700;font-size:13px;
  letter-spacing:.04em;margin-bottom:10px;}
.card-t::before{content:"";width:14px;height:1px;background:var(--gold);}
.hint{font-size:11px;color:var(--tx3);line-height:1.7;}

.seg{display:flex;gap:6px;overflow-x:auto;padding:2px;}
.seg button{flex:0 0 auto;background:var(--panel2);border:1px solid var(--line);
  color:var(--tx2);border-radius:9px;padding:7px 11px;font-size:12px;cursor:pointer;
  font-family:inherit;transition:all .15s;}
.seg button.on{background:linear-gradient(160deg,#2A2418,#1C1810);
  border-color:var(--gold-dim);color:var(--gold-hi);font-weight:700;}

.pricebig{display:flex;align-items:baseline;gap:10px;margin:6px 0 2px;}
.pricebig .v{font-family:'IBM Plex Mono',monospace;font-size:32px;font-weight:600;letter-spacing:-.01em;}
.pricebig .d{font-family:'IBM Plex Mono',monospace;font-size:13px;}
.up{color:var(--buy);} .dn{color:var(--sell);} .fl{color:var(--tx2);}
.livedot{display:inline-block;width:6px;height:6px;border-radius:50%;background:var(--gold);
  margin-right:6px;animation:pl 2.4s infinite;}
@keyframes pl{0%,100%{opacity:1}50%{opacity:.25}}

.tvwrap{border-radius:12px;overflow:hidden;border:1px solid var(--line);margin-top:10px;
  background:#000;}
.tvwrap iframe{width:100%;height:320px;display:block;border:0;}

.drop{border:1.5px dashed var(--gold-dim);border-radius:12px;padding:22px 14px;
  text-align:center;color:var(--tx2);cursor:pointer;transition:all .15s;background:var(--bg2);}
.drop.hover{border-color:var(--gold);background:#181405;color:var(--gold-hi);}
.drop .big{font-size:26px;display:block;margin-bottom:6px;}
.thumb{max-width:100%;border-radius:10px;border:1px solid var(--line);margin-top:10px;}

.btn{display:block;width:100%;border:none;border-radius:11px;padding:13px;
  font-family:inherit;font-size:14px;font-weight:700;cursor:pointer;letter-spacing:.05em;}
.btn-gold{background:linear-gradient(160deg,var(--gold-hi),var(--gold));color:#141005;}
.btn-gold:disabled{opacity:.35;cursor:default;}
.btn-ghost{background:var(--panel2);color:var(--tx2);border:1px solid var(--line);}

.verdict{border-radius:14px;padding:16px;margin-top:12px;text-align:center;
  border:1px solid var(--line);position:relative;overflow:hidden;}
.verdict::after{content:"";position:absolute;inset:0;pointer-events:none;
  background:radial-gradient(120% 90% at 50% 0%,rgba(217,180,91,.10),transparent 60%);}
.verdict .lbl{font-size:11px;color:var(--tx3);letter-spacing:.2em;}
.verdict .word{font-family:'Shippori Mincho',serif;font-size:34px;font-weight:800;margin:4px 0;}
.v-buy .word{color:var(--buy);} .v-sell .word{color:var(--sell);} .v-wait .word{color:var(--wait);}

.kv{display:flex;justify-content:space-between;gap:10px;padding:8px 0;
  border-bottom:1px solid var(--line);font-size:12.5px;}
.kv:last-child{border-bottom:none;}
.kv .k{color:var(--tx2);flex:0 0 auto;}
.kv .v{text-align:right;font-weight:500;word-break:break-all;}
.kv .v.mono{font-size:11px;color:var(--tx2);}

.tag{display:inline-block;padding:2px 8px;border-radius:6px;font-size:11px;font-weight:700;}
.tag-buy{background:rgba(61,214,140,.14);color:var(--buy);}
.tag-sell{background:rgba(240,96,93,.14);color:var(--sell);}
.tag-wait{background:rgba(217,180,91,.14);color:var(--wait);}
.tag-na{background:rgba(155,152,160,.12);color:var(--tx3);}

.meter{height:6px;border-radius:3px;background:var(--panel2);overflow:hidden;margin-top:4px;}
.meter i{display:block;height:100%;background:linear-gradient(90deg,var(--gold-dim),var(--gold-hi));}

.warn{border:1px solid #4A3A16;background:#171204;border-radius:12px;padding:12px;
  font-size:11.5px;line-height:1.8;color:#CDB169;margin-top:12px;}
.warn b{color:var(--gold-hi);}

.symrow{display:flex;justify-content:space-between;align-items:center;padding:12px 4px;
  border-bottom:1px solid var(--line);cursor:pointer;}
.symrow:last-child{border-bottom:none;}
.symrow .nm{font-weight:700;font-size:14px;}
.symrow .sub{font-size:11px;color:var(--tx3);margin-top:2px;}
.symrow .pr{font-family:'IBM Plex Mono',monospace;text-align:right;font-size:14px;}
.grp{font-family:'Shippori Mincho',serif;color:var(--gold);font-size:13px;
  letter-spacing:.15em;margin:18px 2px 4px;}

.svc{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:12px;}
.svc .it{background:var(--panel);border:1px solid var(--line);border-radius:13px;
  padding:14px 12px;cursor:pointer;}
.svc .it .ic{font-size:20px;}
.svc .it .nm{font-weight:700;font-size:13px;margin-top:6px;}
.svc .it .st{font-size:10px;color:var(--tx3);margin-top:3px;}

textarea.note{width:100%;min-height:110px;background:var(--bg2);border:1px solid var(--line);
  border-radius:10px;color:var(--tx);padding:10px;font-family:inherit;font-size:13px;resize:vertical;}
input.wl{width:100%;background:var(--bg2);border:1px solid var(--line);border-radius:10px;
  color:var(--tx);padding:10px;font-family:inherit;font-size:13px;}
.calcgrid{display:grid;grid-template-columns:1fr 1fr;gap:8px;}
.calcgrid label{font-size:11px;color:var(--tx3);display:block;margin-bottom:4px;}
.calcgrid input{width:100%;background:var(--bg2);border:1px solid var(--line);border-radius:9px;
  color:var(--tx);padding:9px;font-family:'IBM Plex Mono',monospace;font-size:13px;}
.sect{font-size:12px;color:var(--gold);font-weight:700;letter-spacing:.08em;
  margin:14px 0 4px;}
.copyok{color:var(--buy);font-size:11px;margin-top:6px;}
</style>
</head>
<body>
<div id="root"></div>
<script type="text/babel" data-presets="env,react">
const {useState,useEffect,useMemo,useRef,useCallback} = React;

/* ============ 銘柄マスタ ============ */
const SYMBOLS = [
 {id:"XAUEUR", name:"XAUEUR",  full:"金 / ユーロ建て", grp:"先物", tv:"OANDA:XAUEUR",  base:3500.00, vol:2.2,  dec:2, cur:"€"},
 {id:"GOLD",   name:"GOLD",    full:"金 / ドル建て",   grp:"先物", tv:"OANDA:XAUUSD",  base:3820.00, vol:2.6,  dec:2, cur:"$"},
 {id:"WTI",    name:"原油 WTI", full:"WTI原油先物",     grp:"先物", tv:"TVC:USOIL",     base:68.40,   vol:0.35, dec:2, cur:"$"},
 {id:"NK225",  name:"日経225", full:"日経平均先物",    grp:"先物", tv:"OSE:NK2251!",   base:41200,   vol:55,   dec:0, cur:"¥"},
 {id:"USDJPY", name:"USD/JPY", full:"米ドル / 円",     grp:"FX",   tv:"FX:USDJPY",     base:154.20,  vol:0.09, dec:3, cur:"¥"},
 {id:"EURUSD", name:"EUR/USD", full:"ユーロ / 米ドル", grp:"FX",   tv:"FX:EURUSD",     base:1.0920,  vol:0.0007,dec:4, cur:"$"},
 {id:"GBPUSD", name:"GBP/USD", full:"英ポンド / 米ドル",grp:"FX",  tv:"FX:GBPUSD",     base:1.2760,  vol:0.0009,dec:4, cur:"$"},
 {id:"BTCUSDT",name:"BTC/USDT",full:"ビットコイン",    grp:"暗号通貨", tv:"BINANCE:BTCUSDT", base:98400, vol:220, dec:1, cur:"$"},
 {id:"ETHUSDT",name:"ETH/USDT",full:"イーサリアム",    grp:"暗号通貨", tv:"BINANCE:ETHUSDT", base:3450,  vol:14,  dec:1, cur:"$"},
 {id:"SOLUSDT",name:"SOL/USDT",full:"ソラナ",          grp:"暗号通貨", tv:"BINANCE:SOLUSDT", base:196.5, vol:1.4, dec:2, cur:"$"},
];
const symById = id => SYMBOLS.find(s=>s.id===id);

/* 時間足（固定UP/DOWNは廃止。方向はニュース＋テクニカルの動的判定） */
const TIMEFRAMES = [
 {id:"M",  jp:"月足",    style:"長期投資",       tv:"M",   coef:2.2},
 {id:"W",  jp:"週足",    style:"ポジショントレード", tv:"W", coef:1.8},
 {id:"D",  jp:"日足",    style:"ポジショントレード", tv:"D", coef:1.5},
 {id:"H4", jp:"4時間足", style:"スイング",       tv:"240", coef:1.2},
 {id:"H1", jp:"1時間足", style:"デイトレード",   tv:"60",  coef:1.0},
 {id:"M15",jp:"15分足",  style:"スキャルピング", tv:"15",  coef:0.7},
];
const NEWS_SOURCES = ["日経電子版","NewsPicks","Yahoo!ファイナンス","The White House","Investing.com"];

/* ============ 決定論ユーティリティ ============
   判定シードは 画像Hash / 銘柄 / 正規化基準価格 / 時間足 のみから生成。
   Date・Math.random・ライブ価格は判定に一切使用しない。 */
function fnv1a(str){
  let h = 0x811c9dc5;
  for(let i=0;i<str.length;i++){
    h ^= str.charCodeAt(i);
    h = (h + ((h<<1)+(h<<4)+(h<<7)+(h<<8)+(h<<24))) >>> 0;
  }
  return h >>> 0;
}
function mulberry32(a){
  return function(){
    a |= 0; a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a>>>15), 1|a);
    t = (t + Math.imul(t ^ (t>>>7), 61|t)) ^ t;
    return ((t ^ (t>>>14)) >>> 0) / 4294967296;
  };
}
async function sha256Hex(buf){
  const d = await crypto.subtle.digest("SHA-256", buf);
  return Array.from(new Uint8Array(d)).map(b=>b.toString(16).padStart(2,"0")).join("");
}

/* ============ AI画像分析（決定論モック） ============
   ※実チャート形状・実勢価格は読み取らない。ロードマップ1〜3実装まではデモ用。 */
function runAnalysis(hashHex, sym, basePrice, tf, newsSnapshot){
  const priceNorm = Number(basePrice).toFixed(sym.dec);
  let key = hashHex + "|" + sym.id + "|" + priceNorm + "|" + tf.id;
  if(newsSnapshot) key += "|news:" + newsSnapshot.id;   // 同一スナップショット⇒同一判定
  const rng = mulberry32(fnv1a(key));
  const R = (a,b)=> a + rng()*(b-a);

  // --- 各分析スコア（-100〜+100, +がBuy方向） ---
  const tech = R(-70,70);
  const indi = R(-60,60);
  const psych = R(-40,40);
  const newsOK = !!newsSnapshot;
  const fund = newsOK ? R(-60,60) : 0;

  // --- ADX相当トレンド強度 ---
  const adx = R(8,55);
  let strengthLabel, tpMul, strengthBias;
  if(adx >= 40){ strengthLabel="強いトレンド";  tpMul=R(1.5,2.0); strengthBias=0; }
  else if(adx >= 28){ strengthLabel="十分なトレンド"; tpMul=R(1.0,1.35); strengthBias=0; }
  else if(adx >= 20){ strengthLabel="弱いトレンド"; tpMul=R(0.6,0.9); strengthBias=0.35; }
  else { strengthLabel="レンジ相場"; tpMul=R(0.45,0.65); strengthBias=0.7; }

  // --- 重み統合（ニュース未取得時は30%を按分せずWait寄り） ---
  const wTech=0.35, wIndi=0.25, wFund=0.30, wPsy=0.10;
  const raw = tech*wTech + indi*wIndi + (newsOK? fund*wFund : 0) + psych*wPsy;
  const buyScore  = Math.max(0, 50 + raw*0.75);
  const sellScore = Math.max(0, 50 - raw*0.75);
  const diff = Math.abs(buyScore - sellScore);

  // --- ヒステリシス（強度が低いほど幅を広げる） ---
  const hysteresis = 8 + (55-adx)*0.45 + (newsOK?0:10);
  let verdict, verdictWhy;
  if(diff <= hysteresis){
    verdict = "Wait";
    verdictWhy = "Buy/Sellスコア差 " + diff.toFixed(1) + " がヒステリシス幅 " + hysteresis.toFixed(1) + " 以内のため見送り";
  } else if(strengthBias > 0.6){
    verdict = "Wait";
    verdictWhy = "ADX相当強度が低くレンジ相場と判定。強度不足のため見送り";
  } else {
    verdict = raw > 0 ? "Buy" : "Sell";
    verdictWhy = "スコア差がヒステリシス幅を超え、トレンド強度も基準を満たすため" + (raw>0?"買い":"売り") + "優勢";
  }
  if(!newsOK && verdict !== "Wait" && diff < hysteresis*1.8){
    verdict = "Wait";
    verdictWhy = "ニュース採掘が未接続のためファンダメンタル30%を按分できず、確証不足で見送り";
  }

  // --- 価格レベル（ATR × 勢い × 時間足係数 × 強度TP倍率） ---
  const atr = sym.vol * tf.coef * R(0.8,1.3);
  const momentum = R(0.7,1.4);
  const dir = verdict==="Buy" ? 1 : verdict==="Sell" ? -1 : (raw>=0?1:-1);
  const bp = Number(basePrice);
  const entryLo = bp - atr*0.30, entryHi = bp + atr*0.30;
  const tp1 = bp + dir*atr*1.0*tpMul*momentum;
  const tp2 = bp + dir*atr*1.8*tpMul*momentum;
  const sl  = bp - dir*atr*0.9;
  const rr = Math.abs(tp1-bp) / Math.abs(sl-bp);

  const conf = verdict==="Wait" ? R(30,48) : Math.min(88, 50 + diff*0.5 + adx*0.4);
  const certainty = !newsOK ? "低" : conf>=70 ? "高" : conf>=55 ? "中" : "低";

  // --- 時間足別判定（ニュース根拠＋テクニカル根拠を必ずセットで保持） ---
  const tfMatrix = TIMEFRAMES.map(t=>{
    const r2 = mulberry32(fnv1a(key + "|tf:" + t.id));
    const techSig = r2() > 0.5 ? "buy" : "sell";
    const techWhy = (techSig==="buy"
      ? "移動平均上方推移・押し目形成（参考値）"
      : "戻り売り優勢・高値切り下げ（参考値）");
    if(!newsOK){
      return {tf:t, call:"見送り",
        newsWhy:"未判定（ニュース検索API未接続）",
        techWhy:techWhy,
        note:"根拠不足のためWait固定"};
    }
    const newsSig = r2() > 0.5 ? "buy" : "sell";
    if(newsSig !== techSig){
      return {tf:t, call:"見送り",
        newsWhy:"ニュース根拠と矛盾", techWhy:techWhy,
        note:"ニュースとテクニカルが矛盾するため自動見送り"};
    }
    return {tf:t, call:techSig, newsWhy:"ニュース根拠と一致", techWhy:techWhy, note:""};
  });

  const fmt = v => v.toFixed(sym.dec);
  return {
    key, hashHex, sym, tf, basePrice: priceNorm, newsOK,
    verdict, verdictWhy, conf: conf.toFixed(0), certainty,
    buyScore: buyScore.toFixed(1), sellScore: sellScore.toFixed(1),
    diff: diff.toFixed(1), hysteresis: hysteresis.toFixed(1),
    adx: adx.toFixed(1), strengthLabel, tpMul: tpMul.toFixed(2),
    atr: fmt(atr), momentum: momentum.toFixed(2),
    tech: tech.toFixed(1), indi: indi.toFixed(1),
    fund: newsOK? fund.toFixed(1) : null, psych: psych.toFixed(1),
    rsi: R(28,72).toFixed(1),
    macd: raw>0 ? "ゴールデンクロス接近（参考値）" : "デッドクロス警戒（参考値）",
    ma: raw>0 ? "短期線が中期線を上抜け試行（参考値）" : "短期線が中期線を下抜け試行（参考値）",
    bb: adx<20 ? "バンド収縮・スクイーズ（参考値）" : "バンド拡張・エクスパンション（参考値）",
    entryLo: fmt(entryLo), entryHi: fmt(entryHi),
    tp1: fmt(tp1), tp2: fmt(tp2), sl: fmt(sl), rr: rr.toFixed(2),
    invalid: verdict==="Buy" ? fmt(sl)+" を明確に下抜けた場合は判定無効"
           : verdict==="Sell" ? fmt(sl)+" を明確に上抜けた場合は判定無効"
           : "明確なブレイクとトレンド強度回復まで判定保留",
    strategy: verdict==="Wait" ? "様子見・レンジ内の小幅利確のみ検討"
      : (verdict==="Buy"?"押し目買い":"戻り売り") + "（" + tf.style + "基準）",
    tfMatrix,
    shortDir: newsOK ? null : {call:"未判定", why:"ニュース検索API未接続のため方向性は表示できません"},
    longDir:  newsOK ? null : {call:"未判定", why:"ニュース検索API未接続のため方向性は表示できません"},
  };
}

/* ============ 仕様書テキスト（Claude貼り付け用コピー） ============ */
const SPEC = [
"# AIマルチ分析 仕様書（Claude貼り付け用）",
"目的: FX・先物・暗号通貨をスマホ一画面で分析。Streamlit + React 18、完全日本語、黒背景×ゴールド、モバイルファースト。",
"画面: ダッシュボード / 銘柄一覧 / サービス / 保管庫 / マーケット",
"銘柄: USD/JPY, EUR/USD, GBP/USD / GOLD, XAUEUR(基準3500.00・€建て独立管理・XAUUSDへ変換禁止), WTI, 日経225 / BTC・ETH・SOL/USDT",
"方向性: 時間足固定UP/DOWN廃止。ニュース採掘(日経電子版/NewsPicks/Yahoo!ファイナンス/The White House/Investing.com)＋テクニカルで動的判定。buy/sell/見送りの3値、根拠必須、矛盾時は自動見送り。出典・日付明記、推測禁止、確度(高中低)表示。",
"判定再現性: シードは画像Hash＋銘柄＋正規化基準価格＋時間足のみ。Date/Math.random/ライブ価格は不使用。ニューススナップショット使用時はスナップショットIDを判定キーに含める。",
"AI総合判断: テクニカル35% / インディケーター25% / ファンダ30%(ニュース採掘) / 心理10% → Buy/Sell/Wait。ニュース未取得時はファンダを按分せずWait寄り。",
"ADX相当トレンド強度・ヒステリシス(僅差はWait、低強度ほど幅拡大)・可変TP(強1.5〜2.0倍/十分1.0〜/弱縮小/レンジWait)。",
"制約: 現状のAI画像分析は画像Hashからの決定論モック。ニュース採掘はAPI接続まで停止し方向性は未判定表示・Wait固定。実取引根拠にならない。",
"ロードマップ: 1.実OHLCV接続(指標本計算・XAUEURは€建てのまま) 2.ニュース採掘接続 3.バックテスト必須(勝率/PF/最大DD/期待値) 4.MTF実整合 5.経済指標フィルター(指標前後エントリー禁止) 6.執行品質記録。",
"資金管理: 精度より資金管理と期待値。1トレードのリスクは残高の一定%以内。損切り事前設定・必ず執行。実弾前にデモで数ヶ月フォワードテスト。",
"注意: 本分析は投資判断の補助情報。最終判断は自身で。"
].join("\n");

/* ============ 共通小物 ============ */
function Tag({call}){
  const m = {buy:["tag-buy","buy"], sell:["tag-sell","sell"], "見送り":["tag-wait","見送り"],
             Buy:["tag-buy","Buy 買い"], Sell:["tag-sell","Sell 売り"], Wait:["tag-wait","Wait 見送り"],
             "未判定":["tag-na","未判定"]};
  const [cls,txt] = m[call] || ["tag-na", call];
  return <span className={"tag "+cls}>{txt}</span>;
}
function KV({k,v,mono}){ return <div className="kv"><span className="k">{k}</span><span className={"v"+(mono?" mono":"")}>{v}</span></div>; }

/* ============ ライブ価格（表示専用・判定不使用） ============ */
function useLivePrice(sym, bias){
  const [p,setP] = useState(sym.base);
  const [chg,setChg] = useState(0);
  useEffect(()=>{ setP(sym.base); setChg(0); },[sym.id]);
  useEffect(()=>{
    const t = setInterval(()=>{
      setP(prev=>{
        const drift = bias==="buy" ? 0.12 : bias==="sell" ? -0.12 : 0; // 動的判定連動・見送り/未判定は中立
        const nxt = prev + sym.vol * ((Math.random()-0.5)*0.6 + drift*0.3);
        setChg(nxt - sym.base);
        return nxt;
      });
    }, 2500);
    return ()=>clearInterval(t);
  },[sym.id, bias]);
  return [p, chg];
}

/* ============ ダッシュボード ============ */
function Dashboard({sym,setSymId,tf,setTfId,history,setHistory}){
  const [img,setImg] = useState(null);          // {name,url,hash}
  const [basePrice,setBasePrice] = useState(String(sym.base.toFixed(sym.dec)));
  const [report,setReport] = useState(null);
  const [hover,setHover] = useState(false);
  const [lot,setLot] = useState("0.10");
  const [risk,setRisk] = useState("1.0");
  const [balance,setBalance] = useState("500000");
  const fileRef = useRef(null);
  const dropRef = useRef(null);

  useEffect(()=>{ setBasePrice(sym.base.toFixed(sym.dec)); setReport(null); },[sym.id]);

  const bias = report ? report.verdict.toLowerCase() : "wait";
  const [live,chg] = useLivePrice(sym, bias==="buy"?"buy":bias==="sell"?"sell":"neutral");

  const loadFile = useCallback(async(file)=>{
    if(!file) return;
    const buf = await file.arrayBuffer();
    const hash = await sha256Hex(buf);
    const url = URL.createObjectURL(file);
    setImg({name:file.name||"clipboard.png", url, hash});
    // ファイル名検出（XAUEUR最優先）
    const nm = (file.name||"").toUpperCase();
    const order = ["XAUEUR","XAUUSD","GOLD","USDJPY","EURUSD","GBPUSD","BTC","ETH","SOL","WTI","NK225","225"];
    for(const k of order){
      if(nm.includes(k)){
        const map = {XAUUSD:"GOLD",BTC:"BTCUSDT",ETH:"ETHUSDT",SOL:"SOLUSDT","225":"NK225"};
        setSymId(map[k]||k); break;
      }
    }
    setReport(null);
  },[setSymId]);

  // クリップボード貼り付け（Safari: 点線エリアをタップ→Cmd+V）
  useEffect(()=>{
    const onPaste = e=>{
      const items = e.clipboardData && e.clipboardData.items;
      if(!items) return;
      for(const it of items){
        if(it.type.indexOf("image")===0){ loadFile(it.getAsFile()); e.preventDefault(); return; }
      }
    };
    window.addEventListener("paste", onPaste);
    return ()=>window.removeEventListener("paste", onPaste);
  },[loadFile]);

  const analyze = ()=>{
    if(!img) return;
    const r = runAnalysis(img.hash, sym, basePrice, tf, null /* ニュースAPI未接続 */);
    setReport(r);
    setHistory(h=>[{
      id:Date.now(), when:new Date().toLocaleString("ja-JP"),
      sym:sym.name, tf:tf.jp, verdict:r.verdict, conf:r.conf, key:r.key
    },...h].slice(0,50));
  };

  const tvSrc = "https://s.tradingview.com/widgetembed/?symbol=" + encodeURIComponent(sym.tv)
    + "&interval=" + tf.tv + "&theme=dark&style=1&locale=ja&hide_top_toolbar=0&hide_legend=1&allow_symbol_change=0&save_image=0";

  const pipVal = Number(basePrice)||sym.base;
  const riskAmt = (Number(balance)||0) * (Number(risk)||0) / 100;
  const slDist = report ? Math.abs(Number(report.sl) - pipVal) : sym.vol;
  const suggLot = slDist>0 ? (riskAmt / (slDist * 10000 / pipVal || 1)) : 0;

  return <div>
    {/* 価格ヘッダ */}
    <div className="card">
      <div className="seg" style={{marginBottom:8}}>
        {SYMBOLS.map(s=> <button key={s.id} className={s.id===sym.id?"on":""} onClick={()=>setSymId(s.id)}>{s.name}</button>)}
      </div>
      <div className="pricebig">
        <span className="v">{sym.cur}{live.toFixed(sym.dec)}</span>
        <span className={"d "+(chg>0?"up":chg<0?"dn":"fl")}>{chg>=0?"＋":"−"}{Math.abs(chg).toFixed(sym.dec)}</span>
      </div>
      <div className="hint"><span className="livedot"></span>疑似ライブ価格（約2.5秒更新・表示専用、AI判定には不使用）。バイアスは動的判定に連動し、見送り/未判定時は中立。</div>
      <div className="seg" style={{marginTop:10}}>
        {TIMEFRAMES.map(t=> <button key={t.id} className={t.id===tf.id?"on":""} onClick={()=>setTfId(t.id)}>{t.jp}</button>)}
      </div>
      <div className="hint" style={{marginTop:6}}>{tf.jp}＝{tf.style}。方向はニュース＋テクニカルの動的判定（固定UP/DOWN廃止）。</div>
      <div className="tvwrap"><iframe key={sym.id+tf.id} src={tvSrc} title="TradingView"></iframe></div>
    </div>

    {/* AI画像分析 */}
    <div className="card">
      <div className="card-t">AI画像チャート分析</div>
      <div ref={dropRef}
        className={"drop"+(hover?" hover":"")}
        onClick={()=>fileRef.current && fileRef.current.click()}
        onDragOver={e=>{e.preventDefault();setHover(true);}}
        onDragLeave={()=>setHover(false)}
        onDrop={e=>{e.preventDefault();setHover(false);loadFile(e.dataTransfer.files[0]);}}>
        <span className="big">📈</span>
        チャート画像を選択 / ドラッグ&ドロップ<br/>
        <span className="hint">Safariはこの点線エリアをクリック後、Cmd+Vで貼り付けできます</span>
      </div>
      <input ref={fileRef} type="file" accept="image/*" style={{display:"none"}}
             onChange={e=>loadFile(e.target.files[0])}/>
      {img && <div>
        <img className="thumb" src={img.url} alt="チャート"/>
        <KV k="ファイル名" v={img.name}/>
        <KV k="画像Hash (SHA-256)" v={img.hash.slice(0,24)+"…"} mono/>
      </div>}
      <div className="sect">分析設定（貼り付け後も常時表示）</div>
      <KV k="分析銘柄" v={sym.name+"（"+sym.full+"）"}/>
      <div className="calcgrid" style={{marginTop:8}}>
        <div><label>分析基準価格（{sym.cur}）</label>
          <input value={basePrice} onChange={e=>setBasePrice(e.target.value)} inputMode="decimal"/></div>
        <div><label>時間足</label>
          <input value={tf.jp+"（"+tf.style+"）"} readOnly/></div>
      </div>
      <div style={{height:10}}/>
      <button className="btn btn-gold" disabled={!img} onClick={analyze}>AI分析を実行</button>
      <div className="hint" style={{marginTop:8}}>同じ画像・銘柄・基準価格・時間足なら常に同一判定（決定論）。現在時刻や乱数は判定に使いません。</div>
    </div>

    {report && <Report r={report}/>}

    {/* 売買価格計算 */}
    <div className="card">
      <div className="card-t">売買価格計算</div>
      <div className="calcgrid">
        <div><label>口座残高（円）</label><input value={balance} onChange={e=>setBalance(e.target.value)} inputMode="numeric"/></div>
        <div><label>許容リスク（%）</label><input value={risk} onChange={e=>setRisk(e.target.value)} inputMode="decimal"/></div>
        <div><label>ロット</label><input value={lot} onChange={e=>setLot(e.target.value)} inputMode="decimal"/></div>
        <div><label>許容損失額</label><input value={"¥"+Math.round(riskAmt).toLocaleString()} readOnly/></div>
      </div>
      <div style={{marginTop:8}}>
        <KV k="SLまでの距離" v={report? report.sl+"（"+slDist.toFixed(sym.dec)+"）" : "分析後に自動反映"}/>
        <KV k="参考推奨ロット" v={report? Math.max(0.01,suggLot).toFixed(2)+"（簡易計算・参考値）" : "—"}/>
      </div>
      <div className="hint">資金管理はエントリー精度より優先。1トレードの許容リスクは残高の一定%以内に固定し、損切りは必ず事前設定・必ず執行してください。</div>
    </div>
  </div>;
}

/* ============ 分析レポート ============ */
function Report({r}){
  const vc = r.verdict==="Buy"?"v-buy":r.verdict==="Sell"?"v-sell":"v-wait";
  const vjp = r.verdict==="Buy"?"買い":r.verdict==="Sell"?"売り":"見送り";
  return <div>
    <div className={"verdict "+vc}>
      <div className="lbl">AI総合判断</div>
      <div className="word">{r.verdict}<span style={{fontSize:16,marginLeft:8}}>{vjp}</span></div>
      <div className="hint">{r.verdictWhy}</div>
      <div style={{marginTop:10}}>
        <div className="hint" style={{textAlign:"left"}}>信頼度 {r.conf}%（判断の確度: {r.certainty}）</div>
        <div className="meter"><i style={{width:r.conf+"%"}}/></div>
      </div>
    </div>

    <div className="card">
      <div className="card-t">AI分析レポート</div>
      <KV k="分析対象銘柄" v={r.sym.name+"（"+r.sym.full+"）"}/>
      <KV k="分析対象時間足" v={r.tf.jp+"（"+r.tf.style+"）"}/>
      <KV k="推奨戦略" v={r.strategy}/>
      <KV k="判断の確度" v={r.certainty + (r.newsOK?"":"（ニュース未接続のため出典なし＝信頼度参考表示のみ）")}/>

      <div className="sect">方向性（ニュース連動・動的判定）</div>
      <KV k="短期（今日〜数日）" v={<span><Tag call={r.shortDir?r.shortDir.call:"未判定"}/> {r.shortDir?r.shortDir.why:""}</span>}/>
      <KV k="長期（数週間〜数ヶ月）" v={<span><Tag call={r.longDir?r.longDir.call:"未判定"}/> {r.longDir?r.longDir.why:""}</span>}/>
      <div className="hint">対象ソース: {NEWS_SOURCES.join(" / ")}。API接続後、出典・記事日付・取得日時を必ず明記します。出典のない判定に信頼度は付与しません。</div>

      <div className="sect">時間足別判定（ニュース根拠＋テクニカル根拠）</div>
      {r.tfMatrix.map(m=> <div className="kv" key={m.tf.id}>
        <span className="k">{m.tf.jp}<br/><span className="hint">{m.tf.style}</span></span>
        <span className="v" style={{textAlign:"right"}}>
          <Tag call={m.call}/><br/>
          <span className="hint">ニュース: {m.newsWhy}<br/>テクニカル: {m.techWhy}{m.note? <br/> : null}{m.note}</span>
        </span>
      </div>)}

      <div className="sect">スコアと判定根拠</div>
      <KV k="Buyスコア / Sellスコア" v={r.buyScore+" / "+r.sellScore}/>
      <KV k="スコア差 / ヒステリシス幅" v={r.diff+" / "+r.hysteresis}/>
      <KV k="ADX相当トレンド強度" v={r.adx+"（"+r.strengthLabel+"）"}/>
      <KV k="TP可変倍率" v={"×"+r.tpMul+"（強度・勢い・時間足係数で補正）"}/>
      <KV k="勢いスコア / 推定ATR" v={r.momentum+" / "+r.atr}/>

      <div className="sect">テクニカル / インディケーター</div>
      <KV k="テクニカル分析（35%）" v={r.tech}/>
      <KV k="インディケーター総合（25%）" v={r.indi}/>
      <KV k="ファンダメンタル（30%）" v={r.newsOK? r.fund : "按分なし（ニュース未取得→Wait寄り）"}/>
      <KV k="市場心理（10%）" v={r.psych}/>
      <KV k="RSI" v={r.rsi}/>
      <KV k="MACD" v={r.macd}/>
      <KV k="移動平均線" v={r.ma}/>
      <KV k="ボリンジャーバンド" v={r.bb}/>

      <div className="sect">価格レベル</div>
      <KV k="エントリーゾーン" v={r.entryLo+" 〜 "+r.entryHi}/>
      <KV k="利確目標1 / 利確目標2" v={r.tp1+" / "+r.tp2}/>
      <KV k="損切り価格" v={r.sl}/>
      <KV k="リスクリワード比" v={"1 : "+r.rr}/>
      <KV k="無効化条件" v={r.invalid}/>

      <div className="sect">判定再現性</div>
      <KV k="判定固定キー" v={r.key} mono/>
      <KV k="画像Hash" v={r.hashHex} mono/>
      <div className="hint">シード生成に使用したのは 画像Hash / 銘柄 / 正規化基準価格({r.basePrice}) / 時間足 のみです。</div>
    </div>

    <div className="warn"><b>現状の制約（重要）</b><br/>
      本分析は画像Hashから決定論的に生成する<b>シミュレーション（モック）</b>であり、実際のチャート形状や実勢価格は読み取っていません。ニュース採掘もAPI未接続のため方向性は未判定です。したがって本判定・エントリーゾーン・TP/SL・信頼度は<b>実取引の根拠になりません</b>。ロードマップ（実価格接続→ニュース接続→バックテスト）実装まではデモ・UI検証用としてご利用ください。<br/><br/>
      ※この分析は投資判断の補助情報です。実際の取引では資金管理を徹底し、最終判断はご自身で行ってください。
    </div>
  </div>;
}

/* ============ 銘柄一覧 ============ */
function SymbolList({setSymId,goDash}){
  const grps = ["FX","先物","暗号通貨"];
  return <div>
    {grps.map(g=> <div key={g}>
      <div className="grp">{g}</div>
      <div className="card" style={{marginTop:6,padding:"4px 14px"}}>
        {SYMBOLS.filter(s=>s.grp===g).map(s=>
          <div className="symrow" key={s.id} onClick={()=>{setSymId(s.id);goDash();}}>
            <div><div className="nm">{s.name}</div><div className="sub">{s.full}{s.id==="XAUEUR" && " ・ユーロ建て独立管理（GOLDへ変換なし）"}</div></div>
            <div className="pr">{s.cur}{s.base.toFixed(s.dec)}<div className="hint">基準価格</div></div>
          </div>)}
      </div>
    </div>)}
  </div>;
}

/* ============ サービス ============ */
function Services(){
  const [copied,setCopied] = useState(false);
  const items = [
    {ic:"🤖",nm:"AIシグナル",st:"実価格接続後に有効化（ロードマップ1）"},
    {ic:"📚",nm:"学習",st:"テクニカル・資金管理の基礎教材（準備中）"},
    {ic:"📰",nm:"ニュース",st:"ニュース検索API未接続（ロードマップ2）"},
    {ic:"🛡️",nm:"リスク管理",st:"許容%固定・損小利大の原則を適用"},
    {ic:"🧪",nm:"バックテスト",st:"未実施（検証前ロジックの信頼度は非表示）"},
    {ic:"📅",nm:"経済指標フィルター",st:"指標前後エントリー禁止（ロードマップ5）"},
  ];
  const copy = ()=>{
    const done = ()=>{setCopied(true);setTimeout(()=>setCopied(false),2000);};
    if(navigator.clipboard && navigator.clipboard.writeText){
      navigator.clipboard.writeText(SPEC).then(done).catch(()=>fallback(done));
    } else fallback(done);
    function fallback(cb){
      const ta=document.createElement("textarea");ta.value=SPEC;document.body.appendChild(ta);
      ta.select();document.execCommand("copy");document.body.removeChild(ta);cb();
    }
  };
  return <div>
    <div className="svc">
      {items.map(it=> <div className="it" key={it.nm}>
        <div className="ic">{it.ic}</div><div className="nm">{it.nm}</div><div className="st">{it.st}</div>
      </div>)}
    </div>
    <div className="card">
      <div className="card-t">Claude貼り付け用 仕様書</div>
      <div className="hint">この仕様書をコピーしてClaudeに貼り付けると、同一仕様でアプリを再生成・改修できます。</div>
      <div style={{height:10}}/>
      <button className="btn btn-gold" onClick={copy}>仕様書をコピー</button>
      {copied && <div className="copyok">✓ クリップボードにコピーしました</div>}
    </div>
    <div className="card">
      <div className="card-t">エントリー精度向上ロードマップ</div>
      {["1. 実価格データ接続（最優先・XAUEURは€建てのまま計算）",
        "2. ニュース採掘接続（出典・日付・取得日時を必ず記録）",
        "3. バックテスト必須（勝率 / PF / 最大DD / 期待値）",
        "4. マルチタイムフレーム実整合（不一致はWaitへ）",
        "5. 経済指標フィルター（雇用統計・CPI・FOMC前後は禁止）",
        "6. 執行品質の記録（スプレッド・スリッページ・約定時間）"]
        .map(t=> <div className="kv" key={t}><span className="k" style={{color:"var(--tx)"}}>{t}</span></div>)}
      <div className="hint" style={{marginTop:8}}>資金管理と期待値がエントリー精度より収益を決めます。実資金投入前に必ずデモ口座で数ヶ月のフォワードテストを行ってください。</div>
    </div>
  </div>;
}

/* ============ 保管庫 ============ */
function Vault({history, watch, setWatch, note, setNote}){
  const [wlIn,setWlIn] = useState("");
  return <div>
    <div className="card">
      <div className="card-t">分析履歴</div>
      {history.length===0 && <div className="hint">まだ分析履歴がありません。ダッシュボードで画像分析を実行すると保存されます。</div>}
      {history.map(h=> <div className="kv" key={h.id}>
        <span className="k">{h.when}<br/><span className="hint">{h.sym}・{h.tf}</span></span>
        <span className="v"><Tag call={h.verdict}/><br/><span className="hint">信頼度 {h.conf}%</span></span>
      </div>)}
    </div>
    <div className="card">
      <div className="card-t">ウォッチリスト</div>
      <div style={{display:"flex",gap:8}}>
        <input className="wl" placeholder="銘柄名を入力（例: XAUEUR）" value={wlIn} onChange={e=>setWlIn(e.target.value)}/>
        <button className="btn btn-ghost" style={{width:80}} onClick={()=>{if(wlIn.trim()){setWatch(w=>[...new Set([...w,wlIn.trim()])]);setWlIn("");}}}>追加</button>
      </div>
      <div style={{marginTop:8}}>
        {watch.map(w=> <div className="kv" key={w}><span className="k" style={{color:"var(--tx)"}}>{w}</span>
          <span className="v" style={{color:"var(--sell)",cursor:"pointer"}} onClick={()=>setWatch(ws=>ws.filter(x=>x!==w))}>削除</span></div>)}
        {watch.length===0 && <div className="hint">ウォッチ銘柄はまだありません。</div>}
      </div>
    </div>
    <div className="card">
      <div className="card-t">取引ノート</div>
      <textarea className="note" placeholder="エントリー根拠・反省点・資金管理メモなどを記録" value={note} onChange={e=>setNote(e.target.value)}/>
      <div className="hint" style={{marginTop:6}}>※セッション内のみ保持（再読み込みで消去）。永続化はロードマップ実装で対応。</div>
    </div>
  </div>;
}

/* ============ マーケット ============ */
function Market(){
  const rows = [
    {nm:"ドル指数（DXY）", v:"—", st:"実データ接続待ち"},
    {nm:"米10年債利回り", v:"—", st:"実データ接続待ち"},
    {nm:"VIX（恐怖指数）", v:"—", st:"実データ接続待ち"},
    {nm:"日経225 / 金 / BTC", v:"基準価格で表示中", st:"疑似ライブ・参考値"},
  ];
  const ev = [
    "米雇用統計（毎月第1金曜）— 発表前後はエントリー禁止",
    "米CPI（毎月中旬）— 発表前後はエントリー禁止",
    "FOMC政策金利発表 — 発表前後はエントリー禁止",
    "日銀金融政策決定会合 — 円クロスは特に注意",
    "ECB理事会 — EUR/USD・XAUEURに影響",
  ];
  return <div>
    <div className="card">
      <div className="card-t">市場概況</div>
      {rows.map(r=> <KV key={r.nm} k={r.nm} v={<span>{r.v}<br/><span className="hint">{r.st}</span></span>}/>)}
      <div className="hint" style={{marginTop:8}}>市場概況の実数値はブローカーAPI / 取引所API接続（ロードマップ1）後に表示します。</div>
    </div>
    <div className="card">
      <div className="card-t">注目イベント</div>
      {ev.map(e=> <div className="kv" key={e}><span className="k" style={{color:"var(--tx)"}}>{e}</span></div>)}
      <div className="hint" style={{marginTop:8}}>経済指標カレンダーAPI接続（ロードマップ5）後、指標接近時は判定をWait固定にし、フィルター発動をレポートに明示します。</div>
    </div>
  </div>;
}

/* ============ ルート ============ */
function App(){
  const [page,setPage] = useState("dash");
  const [symId,setSymId] = useState("XAUEUR");   // 初期分析銘柄はXAUEUR
  const [tfId,setTfId] = useState("H1");
  const [history,setHistory] = useState([]);
  const [watch,setWatch] = useState(["XAUEUR","USD/JPY","BTC/USDT"]);
  const [note,setNote] = useState("");
  const [clock,setClock] = useState("");
  useEffect(()=>{
    const t=setInterval(()=>setClock(new Date().toLocaleTimeString("ja-JP")),1000);
    return ()=>clearInterval(t);
  },[]);
  const sym = symById(symId);
  const tf = TIMEFRAMES.find(t=>t.id===tfId);
  const tabs = [
    {id:"dash",ic:"📊",nm:"ダッシュボード"},
    {id:"sym", ic:"🗂",nm:"銘柄一覧"},
    {id:"svc", ic:"⚙️",nm:"サービス"},
    {id:"vault",ic:"🗄",nm:"保管庫"},
    {id:"mkt", ic:"🌐",nm:"マーケット"},
  ];
  return <div className="app">
    <div className="topbar">
      <div className="brand">AI<em>マルチ</em>分析</div>
      <div className="topclock">{clock}</div>
    </div>
    {page==="dash" && <Dashboard sym={sym} setSymId={setSymId} tf={tf} setTfId={setTfId}
                                 history={history} setHistory={setHistory}/>}
    {page==="sym" && <SymbolList setSymId={setSymId} goDash={()=>setPage("dash")}/>}
    {page==="svc" && <Services/>}
    {page==="vault" && <Vault history={history} watch={watch} setWatch={setWatch} note={note} setNote={setNote}/>}
    {page==="mkt" && <Market/>}
    <div className="tabs"><div className="tabs-in">
      {tabs.map(t=> <div key={t.id} className={"tab"+(page===t.id?" on":"")} onClick={()=>setPage(t.id)}>
        <span className="ic">{t.ic}</span>{t.nm}</div>)}
    </div></div>
  </div>;
}
ReactDOM.createRoot(document.getElementById("root")).render(<App/>);
</script>
</body>
</html>
"""

components.html(HTML, height=1400, scrolling=True)
