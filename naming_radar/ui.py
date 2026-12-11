"""The home page (one page, two steps). Plain HTML, CSS and JavaScript: no outside files, fonts or libraries,
so it loads fast and works on any free host. Served as-is (not a Jinja template)."""

PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Naming Radar</title>
<style>
  :root{
    --bg1:#0b1220; --bg2:#101a30; --ink:#e8edf7; --muted:#9fb0cc; --line:rgba(255,255,255,.10);
    --card:rgba(255,255,255,.055); --accent:#4cc9f0; --accent2:#7b9cff; --ok:#3ddc97; --bad:#ff7b8a;
  }
  *{box-sizing:border-box}
  html,body{margin:0;min-height:100%}
  body{
    font:16px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif; color:var(--ink);
    background:
      radial-gradient(900px 500px at 85% -10%, rgba(76,201,240,.16), transparent 60%),
      radial-gradient(800px 500px at -10% 110%, rgba(123,156,255,.16), transparent 60%),
      linear-gradient(160deg,var(--bg1),var(--bg2));
    background-attachment:fixed;
  }
  /* faint radar rings in the background */
  .rings{position:fixed;inset:0;pointer-events:none;z-index:0;overflow:hidden}
  .rings i{position:absolute;right:-220px;top:-220px;border:1px solid rgba(76,201,240,.12);border-radius:50%}
  .rings i:nth-child(1){width:420px;height:420px;right:-110px;top:-110px}
  .rings i:nth-child(2){width:700px;height:700px;right:-250px;top:-250px}
  .rings i:nth-child(3){width:1000px;height:1000px;right:-400px;top:-400px}
  .rings i:nth-child(4){width:1400px;height:1400px;right:-600px;top:-600px}
  .wrap{position:relative;z-index:1;max-width:1040px;margin:0 auto;padding:36px 20px 60px}
  header{display:flex;align-items:center;gap:14px;margin-bottom:34px}
  .logo{width:44px;height:44px;border-radius:12px;display:grid;place-items:center;
        background:linear-gradient(135deg,var(--accent),var(--accent2));box-shadow:0 8px 24px rgba(76,201,240,.25)}
  .brand b{display:block;font-size:19px;letter-spacing:.2px}
  .brand span{color:var(--muted);font-size:13px}
  h1{font-size:clamp(28px,4.4vw,42px);line-height:1.15;margin:0 0 12px;letter-spacing:-.5px}
  h1 em{font-style:normal;background:linear-gradient(90deg,var(--accent),var(--accent2));-webkit-background-clip:text;background-clip:text;color:transparent}
  .lead{color:var(--muted);max-width:660px;margin:0 0 30px}
  .flow{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 26px}
  .pill{border:1px solid var(--line);background:rgba(255,255,255,.04);color:var(--muted);padding:5px 12px;border-radius:999px;font-size:13px}
  .grid{display:grid;grid-template-columns:1fr 1fr;gap:20px}
  @media(max-width:820px){.grid{grid-template-columns:1fr}}
  .card{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:24px;
        backdrop-filter:blur(10px);-webkit-backdrop-filter:blur(10px);box-shadow:0 18px 50px rgba(0,0,0,.25);
        transition:transform .2s ease,border-color .2s ease}
  .card:hover{transform:translateY(-2px);border-color:rgba(76,201,240,.35)}
  .step{display:inline-flex;align-items:center;gap:8px;color:var(--accent);font-size:12px;font-weight:700;letter-spacing:1.4px;text-transform:uppercase}
  .step b{display:grid;place-items:center;width:22px;height:22px;border-radius:50%;background:rgba(76,201,240,.15)}
  h2{margin:8px 0 6px;font-size:21px}
  .card p.sub{margin:0 0 18px;color:var(--muted);font-size:14px}
  label{display:block;font-size:13px;color:var(--muted);margin:14px 0 6px}
  input[type=text]{width:100%;padding:12px 14px;border-radius:12px;border:1px solid var(--line);background:rgba(8,13,26,.55);
        color:var(--ink);font-size:16px;outline:none;transition:border-color .15s, box-shadow .15s}
  input[type=text]:focus{border-color:var(--accent);box-shadow:0 0 0 3px rgba(76,201,240,.18)}
  .chips{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}
  .chip{cursor:pointer;border:1px solid var(--line);background:rgba(255,255,255,.04);color:var(--ink);padding:6px 12px;border-radius:999px;font-size:13px;transition:all .15s}
  .chip:hover,.chip.on{border-color:var(--accent);background:rgba(76,201,240,.14)}
  .row{display:flex;align-items:center;gap:14px}
  .row2{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:8px}
  @media(max-width:560px){.row2{grid-template-columns:1fr}}
  select,input[type=password]{width:100%;padding:11px 12px;border-radius:12px;border:1px solid var(--line);background:rgba(8,13,26,.55);color:var(--ink);font-size:14px;outline:none}
  select:focus,input[type=password]:focus{border-color:var(--accent);box-shadow:0 0 0 3px rgba(76,201,240,.18)}
  .aibox{margin-top:8px}.aibox.off{display:none}
  .hint{margin:8px 0 0;color:var(--muted);font-size:12.5px;line-height:1.45}.hint a{color:var(--accent)}
  input[type=range]{flex:1;accent-color:var(--accent)}
  .val{min-width:74px;text-align:right;color:var(--accent);font-weight:600}
  .toggle{display:flex;align-items:center;gap:10px;margin-top:16px;color:var(--muted);font-size:14px;cursor:pointer;user-select:none}
  .toggle input{position:absolute;opacity:0}
  .sw{width:40px;height:22px;border-radius:999px;background:rgba(255,255,255,.15);position:relative;transition:background .2s;flex:none}
  .sw:after{content:"";position:absolute;left:3px;top:3px;width:16px;height:16px;border-radius:50%;background:#fff;transition:transform .2s}
  .toggle input:checked + .sw{background:var(--accent)} .toggle input:checked + .sw:after{transform:translateX(18px)}
  .toggle input:focus-visible + .sw{box-shadow:0 0 0 3px rgba(76,201,240,.35)}
  .drop{margin-top:2px;border:1.5px dashed rgba(159,176,204,.45);border-radius:14px;padding:22px 14px;text-align:center;color:var(--muted);
        cursor:pointer;transition:all .15s;background:rgba(8,13,26,.35)}
  .drop:hover,.drop.over{border-color:var(--accent);background:rgba(76,201,240,.08);color:var(--ink)}
  .drop strong{display:block;color:var(--ink);margin-top:4px;word-break:break-all}
  .btn{margin-top:22px;width:100%;padding:14px 18px;border:0;border-radius:12px;font-size:16px;font-weight:700;color:#04101c;cursor:pointer;
       background:linear-gradient(135deg,var(--accent),var(--accent2));box-shadow:0 10px 26px rgba(76,201,240,.28);transition:transform .15s, box-shadow .15s, opacity .15s}
  .btn:hover{transform:translateY(-1px);box-shadow:0 14px 30px rgba(76,201,240,.36)}
  .btn:disabled{opacity:.55;cursor:not-allowed;transform:none}
  .btn.alt{background:linear-gradient(135deg,#8bf0c6,var(--accent));}
  .foot{margin-top:30px;color:var(--muted);font-size:13px;display:flex;flex-wrap:wrap;gap:8px 22px}
  .foot span:before{content:"";display:inline-block;width:6px;height:6px;border-radius:50%;background:var(--accent);margin-right:8px;vertical-align:middle}

  /* loading screen */
  .overlay{position:fixed;inset:0;z-index:50;display:none;place-items:center;text-align:center;padding:24px;
           background:rgba(6,10,20,.82);backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px)}
  .overlay.show{display:grid;animation:fade .25s ease}
  @keyframes fade{from{opacity:0}to{opacity:1}}
  .radar{position:relative;width:170px;height:170px;margin:0 auto 26px;border-radius:50%;
         border:1px solid rgba(76,201,240,.5);
         background:
           radial-gradient(circle, rgba(76,201,240,.9) 0 3px, transparent 4px),
           repeating-radial-gradient(circle, transparent 0 28px, rgba(76,201,240,.22) 29px 30px)}
  .radar:before{content:"";position:absolute;inset:0;border-radius:50%;
         background:conic-gradient(from 0deg, rgba(76,201,240,.55), rgba(76,201,240,0) 28%);animation:spin 2.2s linear infinite}
  .radar b{position:absolute;width:8px;height:8px;border-radius:50%;background:var(--ok);box-shadow:0 0 12px var(--ok);animation:blip 2.2s ease-in-out infinite}
  .radar b:nth-child(1){left:30%;top:28%} .radar b:nth-child(2){left:66%;top:44%;animation-delay:.7s} .radar b:nth-child(3){left:44%;top:70%;animation-delay:1.4s}
  @keyframes spin{to{transform:rotate(360deg)}}
  @keyframes blip{0%,100%{opacity:.1;transform:scale(.6)}50%{opacity:1;transform:scale(1.2)}}
  .overlay h3{margin:0 0 8px;font-size:clamp(20px,3vw,26px)}
  .overlay h3 em{font-style:normal;color:var(--accent)}
  .status{color:var(--muted);min-height:24px;transition:opacity .3s}
  .bar{width:min(340px,80vw);height:4px;border-radius:4px;background:rgba(255,255,255,.1);margin:22px auto 0;overflow:hidden}
  .bar:after{content:"";display:block;height:100%;width:40%;border-radius:4px;background:linear-gradient(90deg,var(--accent),var(--accent2));animation:slide 1.4s ease-in-out infinite}
  @keyframes slide{0%{transform:translateX(-100%)}100%{transform:translateX(260%)}}
  .fine{margin-top:16px;color:var(--muted);font-size:12px;opacity:.8}

  /* result popup */
  .modal{position:fixed;inset:0;z-index:60;display:none;place-items:center;padding:24px;background:rgba(6,10,20,.7);backdrop-filter:blur(6px);-webkit-backdrop-filter:blur(6px)}
  .modal.show{display:grid;animation:fade .2s ease}
  .box{width:min(440px,100%);background:#121c33;border:1px solid var(--line);border-radius:20px;padding:30px 26px;text-align:center;box-shadow:0 30px 80px rgba(0,0,0,.5);animation:pop .25s ease}
  @keyframes pop{from{transform:translateY(10px) scale(.97);opacity:0}to{transform:none;opacity:1}}
  .icon{width:58px;height:58px;border-radius:50%;margin:0 auto 14px;display:grid;place-items:center;font-size:28px;background:rgba(61,220,151,.15);color:var(--ok)}
  .icon.bad{background:rgba(255,123,138,.15);color:var(--bad)}
  .box h4{margin:0 0 8px;font-size:20px}
  .box p{margin:0 0 20px;color:var(--muted)}
  .box .btn{margin-top:0}
  @media (prefers-reduced-motion: reduce){*{animation-duration:.01ms !important;animation-iteration-count:1 !important;transition:none !important}}
</style>
</head>
<body>
<div class="rings"><i></i><i></i><i></i><i></i></div>

<div class="wrap">
  <header>
    <div class="logo" aria-hidden="true">
      <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#04101c" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4"/><path d="M12 12l6-6"/></svg>
    </div>
    <div class="brand"><b>Naming Radar</b><span>Brand Acumen</span></div>
  </header>

  <h1>Spot the next <em>naming opportunity</em><br>before anyone else does.</h1>
  <p class="lead">Type an industry. Naming Radar reads public sources, checks every claim against the Playbook, and gives you an Excel to review.
     Approve the rows you like and it writes the outreach drafts.</p>
  <div class="flow">
    <span class="pill">1 &nbsp;Find &amp; score</span><span class="pill">2 &nbsp;Human review in Excel</span><span class="pill">3 &nbsp;Outreach drafts in Word</span>
  </div>

  <div class="grid">
    <!-- STEP 1 -->
    <section class="card">
      <div class="step"><b>1</b> Find opportunities</div>
      <h2>Create the Excel</h2>
      <p class="sub">Searches public news for events that create a naming need, opens the pages, checks the name is not already chosen, and scores each company.</p>
      <form id="findForm" autocomplete="off">
        <label for="domain">Domain</label>
        <input id="domain" name="domain" type="text" value="pharma" maxlength="60" required placeholder="e.g. pharma, medical, tech, new phones, automobile">
        <div class="chips" id="chips">
          <button type="button" class="chip" data-v="pharma">Pharma</button>
          <button type="button" class="chip" data-v="medical">Medical</button>
          <button type="button" class="chip" data-v="tech">Tech</button>
          <button type="button" class="chip" data-v="new phones">New phones</button>
          <button type="button" class="chip" data-v="automobile">Automobile</button>
        </div>
        <label for="days">Freshness limit (newest news must be this recent)</label>
        <div class="row"><input id="days" name="days" type="range" min="7" max="60" value="60"><span class="val" id="daysVal">60 days</span></div>
        <label for="scope">Where to look</label>
        <select id="scope" name="scope">
          <option value="world" selected>Whole world: English news everywhere, trade and business press, and local-language leads</option>
          <option value="english">English news everywhere, trade and business press (all verified)</option>
          <option value="us">Quick: event searches only</option>
        </select>
        <p class="hint">Local-language hits are never scored: they go to a "Worldwide leads" sheet with a translate link, unverified, for a person to read. Online runs stop searching after about 2 minutes; the Run log says how many searches ran.</p>
        <label for="requested">How many do you want? (a target, the list is never padded)</label>
        <input id="requested" name="requested" type="text" inputmode="numeric" pattern="[0-9]*" maxlength="2" placeholder="optional, e.g. 5">
        <label class="toggle"><input type="checkbox" id="roFind" name="keep_ro"><span class="sw"></span>Also list companies with only one kind of signal (research only, more rows to read)</label>
        <label class="toggle"><input type="checkbox" id="aiFind" name="ai"><span class="sw"></span>Double-check each candidate with a free AI model (can only set a row aside on a quote)</label>
        <label class="toggle"><input type="checkbox" id="sample" name="sample"><span class="sw"></span>Use synthetic sample data (fake companies, no internet needed)</label>
        <button class="btn" id="findBtn" type="submit">Create the Excel</button>
      </form>
    </section>

    <!-- STEP 2 -->
    <section class="card">
      <div class="step"><b>2</b> After human approval</div>
      <h2>Create the Word drafts</h2>
      <p class="sub">Upload the Excel with Approve = Yes on the rows you want (up to 8 online). Each company is researched again today, then you get primary and backup emails for Day 0, 5 and 12.</p>
      <form id="draftForm" autocomplete="off">
        <label>Reviewed Excel</label>
        <div class="drop" id="drop" tabindex="0" role="button" aria-label="Choose the reviewed Excel file">
          <span id="dropText">Drop the .xlsx here or click to choose</span><strong id="fileName"></strong>
        </div>
        <input id="xlsx" name="xlsx" type="file" accept=".xlsx" hidden>
        <label class="toggle"><input type="checkbox" id="ai" name="ai" checked><span class="sw"></span>Company-specific wording with a free AI model</label>
        <div id="aiBox" class="aibox">
          <p class="hint">The model only rewords verified facts. Code checks every number, name and quote, and falls back to the plain template if anything is off. No contact names or emails are ever sent to it.</p>
          <div class="row2">
            <select id="ai_provider" name="ai_provider" aria-label="Free AI provider">
              <option value="">Use the server's default (no key needed)</option>
              <option value="gemini">Google Gemini (free key)</option>
              <option value="groq">Groq (free key)</option>
              <option value="openrouter">OpenRouter (free key)</option>
              <option value="mistral">Mistral (free key)</option>
              <option value="cerebras">Cerebras (free key)</option>
            </select>
            <input id="ai_key" name="ai_key" type="password" autocomplete="off" maxlength="300" placeholder="or paste your own free key (optional)">
          </div>
          <p class="hint">A key you paste is used for this request only. It is never saved or logged. Free keys: <a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener">Gemini</a>, <a href="https://console.groq.com/keys" target="_blank" rel="noopener">Groq</a>, <a href="https://openrouter.ai/keys" target="_blank" rel="noopener">OpenRouter</a>.</p>
        </div>
        <p class="hint">End Of Year Outreach is off unless you ask for it: add a column named <b>EOY</b> to the Opportunities sheet and type Yes on the companies that should get it.</p>
        <button class="btn alt" id="draftBtn" type="submit">Create the Word file</button>
      </form>
    </section>
  </div>

  <div class="foot"><span>Public information only</span><span>Nothing is stored on the server; a pasted key is never saved</span><span>A person approves every contact</span></div>
</div>

<!-- loading screen -->
<div class="overlay" id="overlay" role="alertdialog" aria-live="polite" aria-labelledby="ovTitle">
  <div>
    <div class="radar"><b></b><b></b><b></b></div>
    <h3 id="ovTitle"></h3>
    <div class="status" id="status"></div>
    <div class="bar"></div>
    <div class="fine" id="fine">Please keep this tab open. Live searches can take a few minutes.</div>
  </div>
</div>

<!-- result popup -->
<div class="modal" id="modal" role="dialog" aria-modal="true" aria-labelledby="mTitle">
  <div class="box">
    <div class="icon" id="mIcon">&#10003;</div>
    <h4 id="mTitle"></h4>
    <p id="mText"></p>
    <button class="btn" id="mOk" type="button">OK</button>
  </div>
</div>

<script>
(function(){
  var $ = function(id){return document.getElementById(id)};
  var overlay=$("overlay"), modal=$("modal"), timer=null, busy=false;

  // domain chips + days label
  var domain=$("domain");
  function markChip(){document.querySelectorAll(".chip").forEach(function(c){c.classList.toggle("on", c.dataset.v===domain.value.trim().toLowerCase())})}
  document.querySelectorAll(".chip").forEach(function(c){c.addEventListener("click",function(){domain.value=c.dataset.v;markChip()})});
  domain.addEventListener("input",markChip); markChip();
  $("days").addEventListener("input",function(){$("daysVal").textContent=this.value+" days"});
  function syncAi(){$("aiBox").classList.toggle("off",!($("ai").checked||$("aiFind").checked))}
  $("ai").addEventListener("change",syncAi);$("aiFind").addEventListener("change",syncAi);syncAi();
  function withKey(form){var fd=new FormData(form);fd.set("ai_provider",$("ai_provider").value);fd.set("ai_key",$("ai_key").value);return fd}

  // file picker with drag and drop
  var drop=$("drop"), file=$("xlsx");
  function showFile(){$("fileName").textContent=file.files.length?file.files[0].name:"";$("dropText").textContent=file.files.length?"Selected file:":"Drop the .xlsx here or click to choose"}
  drop.addEventListener("click",function(){file.click()});
  drop.addEventListener("keydown",function(e){if(e.key==="Enter"||e.key===" "){e.preventDefault();file.click()}});
  file.addEventListener("change",showFile);
  ["dragenter","dragover"].forEach(function(t){drop.addEventListener(t,function(e){e.preventDefault();drop.classList.add("over")})});
  ["dragleave","drop"].forEach(function(t){drop.addEventListener(t,function(e){e.preventDefault();drop.classList.remove("over")})});
  drop.addEventListener("drop",function(e){if(e.dataTransfer.files.length){file.files=e.dataTransfer.files;showFile()}});

  function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]})}

  function startLoading(title, lines){
    $("ovTitle").innerHTML=title; var i=0, st=$("status"); st.textContent=lines[0];
    clearInterval(timer);
    timer=setInterval(function(){i=(i+1)%lines.length;st.style.opacity=0;setTimeout(function(){st.textContent=lines[i];st.style.opacity=1},250)},3200);
    overlay.classList.add("show"); busy=true; $("findBtn").disabled=$("draftBtn").disabled=true;
  }
  function stopLoading(){clearInterval(timer);overlay.classList.remove("show");busy=false;$("findBtn").disabled=$("draftBtn").disabled=false}

  function popup(ok,title,text){
    var ic=$("mIcon"); ic.className="icon"+(ok?"":" bad"); ic.innerHTML=ok?"&#10003;":"!";
    $("mTitle").textContent=title; $("mText").textContent=text; modal.classList.add("show"); $("mOk").focus();
  }
  $("mOk").addEventListener("click",function(){modal.classList.remove("show");window.scrollTo({top:0,behavior:"smooth"})});

  function fileNameFrom(res,fallback){
    var cd=res.headers.get("Content-Disposition")||"", m=/filename\*?=(?:UTF-8'')?"?([^";]+)"?/i.exec(cd);
    return m?decodeURIComponent(m[1]):fallback;
  }
  function saveBlob(blob,name){
    var a=document.createElement("a"), url=URL.createObjectURL(blob);
    a.href=url;a.download=name;document.body.appendChild(a);a.click();a.remove();setTimeout(function(){URL.revokeObjectURL(url)},4000);
  }
  async function errorText(res){
    var t=""; try{t=await res.text()}catch(e){}
    var m=/<p>([\s\S]*?)<\/p>/i.exec(t); if(m) return m[1].replace(/<[^>]+>/g,"").trim();
    if(res.status===504||res.status===408) return "The search took too long for the online version. Try a shorter look-back, or run it on your computer.";
    return "Something went wrong (code "+res.status+"). Please try again.";
  }

  // On a server that keeps running (not Vercel) the run happens in the background and this page shows its progress.
  var asyncMode=false;
  fetch("/config").then(function(r){return r.json()}).then(function(j){asyncMode=!!j.async}).catch(function(){});
  function wait(ms){return new Promise(function(r){setTimeout(r,ms)})}
  async function runJob(url, fd, fallbackName){
    var res=await fetch(url+"/start",{method:"POST",body:fd});
    if(!res.ok) throw new Error(await errorText(res));
    var id=(await res.json()).id, st=$("status"), misses=0;
    clearInterval(timer);
    for(;;){
      await wait(2000);
      var j=null;
      try{
        var s=await fetch("/job/"+id);
        if(!s.ok) throw new Error(await errorText(s));
        j=await s.json(); misses=0;
      }catch(err){ if(++misses>5) throw err; continue }
      st.textContent=j.msg+(j.total?" ("+j.done+" of "+j.total+")":"")+" · "+j.seconds+" s";
      if(j.state==="error") throw new Error(j.error||"Something went wrong. Please try again.");
      if(j.state==="done") break;
    }
    var f=await fetch("/job/"+id+"/file");
    if(!f.ok) throw new Error(await errorText(f));
    return {blob:await f.blob(), name:fileNameFrom(f,fallbackName)};
  }

  async function run(url, fd, fallbackName){
    if(asyncMode) return runJob(url, fd, fallbackName);
    var res=await fetch(url,{method:"POST",body:fd});
    if(!res.ok) throw new Error(await errorText(res));
    return {blob:await res.blob(), name:fileNameFrom(res,fallbackName)};
  }

  $("findForm").addEventListener("submit",async function(e){
    e.preventDefault(); if(busy) return;
    var d=domain.value.trim(); if(!d){domain.focus();return}
    var sample=$("sample").checked;
    startLoading("Looking out for naming opportunities for &ldquo;<em>"+esc(d)+"</em>&rdquo;",
      sample?["Loading the synthetic sample data","Applying the Playbook checks","Scoring each opportunity","Building your Excel"]
            :["Searching news for deals, carve-outs, launches and promised names","Reading the pages that look like a naming moment","Checking every quote against its source","Checking that the name is not already chosen","Scoring against the six Playbook criteria","Building your Excel"]);
    try{
      var r=await run("/find",withKey($("findForm")),"Naming_Opportunities.xlsx");
      saveBlob(r.blob,r.name); stopLoading();
      popup(true,"Excel is ready","Opportunities are ready for human review. Open the file, click every source link, and set Approve = Yes on the rows you want.");
    }catch(err){stopLoading();popup(false,"Could not create the Excel",err.message||"Network error. Please try again.")}
  });

  $("draftForm").addEventListener("submit",async function(e){
    e.preventDefault(); if(busy) return;
    if(!file.files.length){popup(false,"Choose your Excel","Pick the reviewed .xlsx file first (the one with Approve = Yes).");return}
    startLoading("Writing the outreach drafts",["Reading your approved rows","Researching each company in today's news","Checking the name is still unannounced","Matching a case study and writing the emails","Fact-checking every sentence and running the rules","Building your Word file"]);
    try{
      var r=await run("/draft",withKey($("draftForm")),"Outreach_Drafts.docx");
      saveBlob(r.blob,r.name); stopLoading();
      popup(true,"Word file is ready","Outreach drafts are ready, written only for rows a person approved. Edit them in your own voice and fix any [bracketed] placeholder before sending.");
    }catch(err){stopLoading();popup(false,"Could not create the Word file",err.message||"Network error. Please try again.")}
  });
})();
</script>
</body>
</html>
"""
