"""Build the two share images (question and answer) from the saved no-blocks results.

Usage: python3 build_cards.py <no_blocks.json> <out_dir>
The win probabilities and win totals are read from the results file. The data and model sizes in the
method box (games, seasons, situations solved) are typed in below and must be updated if the model changes.
"""
import os
import json
import subprocess
import sys

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

CSS = r"""
@font-face{font-family:"Cond";font-weight:900;src:local("AvenirNextCondensed-Heavy"),local("Avenir Next Condensed Heavy");}
@font-face{font-family:"Cond";font-weight:700;src:local("AvenirNextCondensed-Bold"),local("Avenir Next Condensed Bold");}
@font-face{font-family:"Cond";font-weight:600;src:local("AvenirNextCondensed-DemiBold"),local("Avenir Next Condensed Demi Bold");}
@font-face{font-family:"Cond";font-weight:500;src:local("AvenirNextCondensed-Medium"),local("Avenir Next Condensed Medium");}
@font-face{font-family:"Yard";src:local("DINCondensed-Bold"),local("DIN Condensed Bold");}
:root{
  /* layout: one column on an 88px margin. Headline states the finding, the head-to-head split is the single
     focal block (a 100-yard field), season wins sit below as two stacked rows on one scale, method is a quiet strip.
     Type scale: 22 label, 26 body, 66 headline and values, 150 hero. One ink per surface: chalk on turf, turf on color. */
  --turf:#0d1f17;
  --ink:#0d1f17;
  --chalk:#f4f1e6;
  --chalk-2:#9fb0a4;
  --rule:rgba(244,241,230,.16);
  --back:#e76624;
  --kick:#338ced;
  --cond:"Cond","Avenir Next Condensed","Arial Narrow",sans-serif;
}
*{box-sizing:border-box;}
html,body{margin:0;background:var(--turf);}
.card{position:relative;width:1600px;height:900px;overflow:hidden;color:var(--chalk);font-family:var(--cond);
  background:radial-gradient(1100px 520px at 18% -8%,rgba(244,241,230,.075),transparent 70%),linear-gradient(#0e2118,#0a1912);}
.card::before{content:"";position:absolute;top:0;bottom:0;left:16.8px;right:0;
  background:repeating-linear-gradient(90deg,rgba(244,241,230,.022) 0 71.2px,transparent 71.2px 142.4px);}
.in{position:absolute;inset:0;padding:42px 88px 0;}
.eyebrow{display:flex;justify-content:space-between;font-size:22px;font-weight:600;letter-spacing:3.2px;color:var(--chalk-2);text-transform:uppercase;}
h1{margin:12px 0 0;font-size:64px;line-height:1.07;font-weight:700;letter-spacing:-.5px;}
h1 span{background-repeat:no-repeat;background-size:100% 6px;background-position:0 92%;}
h1 .b{background-image:linear-gradient(var(--back),var(--back));}
h1 .k{background-image:linear-gradient(var(--kick),var(--kick));}
.label{margin-top:26px;font-size:22px;font-weight:700;letter-spacing:3.2px;text-transform:uppercase;}
.label em{font-style:normal;font-weight:500;color:var(--chalk-2);margin-left:14px;}
.duel{position:relative;display:flex;gap:3px;height:212px;margin-top:12px;border-radius:12px;overflow:hidden;}
.blk{position:relative;padding:22px 32px 0;color:var(--ink);min-width:0;}
.blk.b{background:var(--back);} .blk.k{background:var(--kick);text-align:right;}
.nm{font-size:27px;font-weight:700;letter-spacing:2.6px;}
.num{font-size:138px;font-weight:900;line-height:.86;letter-spacing:-3px;margin-top:0;white-space:nowrap;}
.num sup{font-size:64px;letter-spacing:0;vertical-align:top;position:relative;top:8px;margin-left:3px;}
.marks{position:absolute;left:0;top:0;pointer-events:none;}
.rows{margin-top:14px;display:grid;row-gap:14px;}
.rowp{display:grid;grid-template-columns:290px 910px 1fr;align-items:center;height:56px;}
.name{display:flex;align-items:center;gap:14px;font-size:26px;font-weight:700;letter-spacing:2.4px;}
.chip{width:22px;height:22px;border-radius:5px;display:block;flex:none;}
.chip.b{background:var(--back);} .chip.k{background:var(--kick);}
.val{text-align:right;white-space:nowrap;}
.val b{font-size:66px;font-weight:900;line-height:.85;letter-spacing:-1px;}
.val span{font-size:24px;font-weight:600;color:var(--chalk-2);margin-left:8px;letter-spacing:.5px;}
.method{display:grid;grid-template-columns:repeat(3,1fr);margin-top:26px;padding-top:20px;border-top:2px solid var(--rule);}
.m{padding:0 28px;border-left:2px solid var(--rule);}
.m:first-child{padding-left:0;border-left:0;}
.m b{display:block;font-size:34px;font-weight:900;line-height:1;letter-spacing:-.2px;}
.m span{display:block;margin-top:6px;font-size:23px;font-weight:500;line-height:1.2;color:var(--chalk-2);}
.foot{position:absolute;left:88px;right:88px;bottom:26px;font-size:20px;font-weight:500;letter-spacing:.3px;color:var(--chalk-2);opacity:.82;}

/* question card */
.q h1{font-size:100px;line-height:1.0;margin-top:22px;letter-spacing:-1.2px;white-space:nowrap;}
.q .duel{height:430px;margin-top:40px;}
.q .blk{flex:1;padding:38px 42px 0;}
.q .blk.k{text-align:left;}
.q .nm{font-size:30px;}
.q .blk p{margin:22px 0 0;white-space:nowrap;font-size:56px;font-weight:700;line-height:1.1;letter-spacing:-.3px;}
.q .blk p em{display:block;font-style:normal;font-weight:600;font-size:44px;margin-top:14px;opacity:.72;}
.rules{margin-top:42px;font-size:36px;font-weight:500;line-height:1.3;color:var(--chalk-2);}
.rules b{color:var(--chalk);font-weight:700;}
.q .foot{font-size:26px;bottom:34px;opacity:1;}
"""

JS = r"""
(function(){
  var NS='http://www.w3.org/2000/svg';
  function el(n,a,t,p){var e=document.createElementNS(NS,n);for(var k in a)e.setAttribute(k,a[k]);if(t)e.textContent=t;p.appendChild(e);return e;}
  // field markings over the split block: 100 yards across its width, drawn in the block's ink
  document.querySelectorAll('svg.marks').forEach(function(svg){
    var W=parseFloat(svg.getAttribute('width')),H=parseFloat(svg.getAttribute('height')),Y=W/100,sx=parseFloat(svg.dataset.split)*Y,INK='#0d1f17';
    for(var y=1;y<100;y++){
      var x=y*Y; if(Math.abs(x-sx)<5) continue;
      if(y%10===0) el('line',{x1:x,x2:x,y1:0,y2:H,stroke:INK,'stroke-opacity':.10,'stroke-width':2},null,svg);
      var h=(y%10===0)?0:((y%5===0)?13:7);
      if(h) el('line',{x1:x,x2:x,y1:H-h,y2:H,stroke:INK,'stroke-opacity':.42,'stroke-width':1.5},null,svg);
    }
    for(var t=10;t<=90;t+=10){
      var n=String(t<=50?t:100-t),x=t*Y;
      if(Math.abs(x-sx)<22) continue;   // a yard number that would straddle the seam is left off
      var a={y:H-13,'font-family':'Yard, DIN Condensed, sans-serif','font-size':24,fill:INK,'fill-opacity':.55};
      el('text',Object.assign({x:x-5,'text-anchor':'end'},a),n[0],svg);
      el('text',Object.assign({x:x+5,'text-anchor':'start'},a),n[1],svg);
    }
  });
  // season pips: one per game on a shared scale, filled by projected wins
  document.querySelectorAll('svg.pips').forEach(function(p){
    var wins=parseFloat(p.dataset.wins),col=p.dataset.color,S=46,G=8,HT=40;
    for(var i=0;i<17;i++){
      var x=i*(S+G),f=Math.max(0,Math.min(1,wins-i));
      el('rect',{x:x,y:0,width:S,height:HT,rx:6,fill:'rgba(244,241,230,.10)'},null,p);
      if(f>0){var id='c'+col.slice(1)+i,cp=el('clipPath',{id:id},null,p);el('rect',{x:x,y:0,width:S*f,height:HT},null,cp);
        el('rect',{x:x,y:0,width:S,height:HT,rx:6,fill:col,'clip-path':'url(#'+id+')'},null,p);}
    }
  });
})();
"""

ANSWER = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Exactly-2 back vs perfect kicker</title><style>__CSS__</style></head>
<body><div class="card">
 <div class="in">
  <div class="eyebrow"><span>Exactly-2 back vs perfect kicker</span><span>Solved with 10 seasons of NFL data</span></div>
  <h1>__HEADLINE__</h1>
  <div class="label">Head to head<em>chance to win</em></div>
  <div class="duel">
   <div class="blk b" style="width:calc(__SPLIT__% - 1.5px)"><div class="nm">EXACTLY-2 BACK</div><div class="num">__BACK_PCT__<sup>%</sup></div></div>
   <div class="blk k" style="flex:1"><div class="nm">PERFECT KICKER</div><div class="num">__KICK_PCT__<sup>%</sup></div></div>
   <svg class="marks" width="1424" height="212" data-split="__SPLIT__" role="img" aria-label="Head-to-head wins drawn as a 100-yard field: exactly-2 back __BACK_PCT__ percent, perfect kicker __KICK_PCT__ percent"></svg>
  </div>
  <div class="label">17-game season<em>projected wins against average teams</em></div>
  <div class="rows">
   <div class="rowp"><div class="name"><i class="chip b"></i>EXACTLY-2 BACK</div><svg class="pips" width="910" height="40" data-wins="__BACK_WINS__" data-color="#e76624"></svg><div class="val"><b>__BACK_WINS__</b><span>wins</span></div></div>
   <div class="rowp"><div class="name"><i class="chip k"></i>PERFECT KICKER</div><svg class="pips" width="910" height="40" data-wins="__KICK_WINS__" data-color="#338ced"></svg><div class="val"><b>__KICK_WINS__</b><span>wins</span></div></div>
  </div>
  <div class="method">
   <div class="m"><b>2,639 real games</b><span>Ten NFL seasons of plays, 2016 to 2025</span></div>
   <div class="m"><b>3.1 billion situations</b><span>solved per matchup, both coaches always optimal</span></div>
   <div class="m"><b>__ROBUST_FIG__</b><span>__ROBUST_TXT__</span></div>
  </div>
 </div>
 <div class="foot">Every other player on both rosters is league average. No blocked kicks. Season wins are 17 times the chance to beat an average team. Data: nflverse.</div>
</div><script>__JS__</script></body></html>
"""

QUESTION = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Would you rather: exactly-2 back or perfect kicker</title><style>__CSS__</style></head>
<body><div class="card q">
 <div class="in">
  <div class="eyebrow"><span>Would you rather</span><span>NFL general manager edition</span></div>
  <h1>Which one wins you more games?</h1>
  <div class="duel">
   <div class="blk b"><div class="nm">EXACTLY-2 BACK</div><p>A running back who gains<br>exactly 2 yards every carry.<em>Never more, never less.</em></p></div>
   <div class="blk k"><div class="nm">PERFECT KICKER</div><p>A kicker who is good from<br>anywhere on the field.<em>Never misses, never blocked.</em></p></div>
   <svg class="marks" width="1424" height="430" data-split="50" role="img" aria-label="A 100-yard field split evenly between the two options"></svg>
  </div>
  <div class="rules"><b>The rules.</b> Every other player on both rosters is league average, and both coaches call a smart game.</div>
 </div>
 <div class="foot">Pick one before you look at the answer.</div>
</div><script>__JS__</script></body></html>
"""


def fill(tpl, kv):
    for k, v in kv.items():
        tpl = tpl.replace(f"__{k}__", str(v))
    assert "__" not in tpl, tpl.split("__")[1][:40]
    return tpl


def shot(html_path, png_path, profile):
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2",
                    "--window-size=1600,900", f"--user-data-dir={profile}", f"--screenshot={png_path}",
                    f"file://{html_path}"], check=True, capture_output=True)


def main(res_path, out_dir):
    out_dir = os.path.abspath(out_dir)
    m = json.load(open(res_path))["matchups"]
    kick_h2h = m["perfect kicker vs exactly-2 back [optimal]"]["win_prob_A"]
    wk = 17 * m["perfect kicker vs average team [optimal]"]["win_prob_A"]
    wb = 17 * m["exactly-2 back vs average team [optimal]"]["win_prob_A"]
    kick_h2h_rm = m["perfect kicker vs exactly-2 back [real mix]"]["win_prob_A"]
    kick_pct = round(100 * kick_h2h)
    back_pct = 100 - kick_pct
    span = {"back": '<span class="b">The back</span>', "kicker": '<span class="k">The kicker</span>'}
    h2h_lead = "kicker" if kick_h2h > 0.5 else "back"
    season_lead = "kicker" if round(wk, 1) > round(wb, 1) else ("back" if round(wb, 1) > round(wk, 1) else None)
    if season_lead is None:
        headline = f"{span[h2h_lead]} wins the matchup.<br>Over a season they finish level."
    elif season_lead == h2h_lead:
        headline = f"{span[h2h_lead]} wins the matchup<br>and has the better season."
    else:
        headline = f"{span[h2h_lead]} wins the matchup.<br>{span[season_lead]} has the better season."
    a = kick_h2h if h2h_lead == "kicker" else 1 - kick_h2h
    b = kick_h2h_rm if h2h_lead == "kicker" else 1 - kick_h2h_rm
    lo, hi = sorted((round(100 * a), round(100 * b)))
    if b > 0.5:
        rob_fig = f"{lo} to {hi}% head to head" if lo != hi else f"{lo}% head to head"
        rob_txt = f"for the {h2h_lead}, with optimal or real NFL play-calling"
    else:
        rob_fig = "A close call"
        rob_txt = f"With real NFL pass and run rates, the {h2h_lead}'s head-to-head chance is {round(100 * b)}%."
    kv = {"CSS": CSS, "JS": JS, "HEADLINE": headline, "SPLIT": f"{100 * (1 - kick_h2h):.2f}",
          "BACK_PCT": back_pct, "KICK_PCT": kick_pct, "BACK_WINS": f"{wb:.1f}", "KICK_WINS": f"{wk:.1f}",
          "ROBUST_FIG": rob_fig, "ROBUST_TXT": rob_txt}
    a_html, q_html = f"{out_dir}/answer.html", f"{out_dir}/question.html"
    open(a_html, "w").write(fill(ANSWER, kv))
    open(q_html, "w").write(fill(QUESTION, {"CSS": CSS, "JS": JS}))
    shot(a_html, f"{out_dir}/kicker_vs_back_answer.png", f"{out_dir}/.chrome")
    shot(q_html, f"{out_dir}/kicker_vs_back_question.png", f"{out_dir}/.chrome")
    print("back", back_pct, "kicker", kick_pct, "| wins back", kv["BACK_WINS"], "kicker", kv["KICK_WINS"], "|", rob_fig, "|", headline)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
