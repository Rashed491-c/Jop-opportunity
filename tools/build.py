#!/usr/bin/env python3
"""يبني نسخة الموقع المستقل (GitHub Pages + Firebase) من ملف النظام الأصلي."""
import re, sys, pathlib

SRC = pathlib.Path("/home/user/jobsys/index.html")
OUT = pathlib.Path("/home/user/site/index.html")
s = SRC.read_text(encoding="utf8")

def rep(old, new, count=1):
    global s
    if s.count(old) < 1:
        sys.exit("pattern not found: " + old[:80])
    s = s.replace(old, new, count)

# 1) مكتبات Firebase والإعدادات + أنماط شاشة الدخول
rep("</head>", """<style>
#login{position:fixed;inset:0;z-index:200;display:none;align-items:center;justify-content:center;background:var(--bg,#f6f5f2)}
#login.open{display:flex}
#login form{width:min(380px,92vw);background:var(--card,#fff);border:1px solid var(--line,#ddd);border-radius:12px;padding:26px;display:grid;gap:12px}
#login h1{margin:0 0 4px;font-size:22px}
#login .err{color:#b42318;font-size:14px;min-height:1em}
</style>
<script src="vendor/firebase-app-compat.js"></script>
<script src="vendor/firebase-auth-compat.js"></script>
<script src="vendor/firebase-firestore-compat.js"></script>
<script src="config.js"></script>
</head>""")

# 2) شاشة الدخول
rep("<body>", """<body>
<div id="login"><form id="loginForm" autocomplete="on">
  <h1>نظام التقديم الذكي</h1><p class="small" style="margin:0">سجّل الدخول للمتابعة</p>
  <label>البريد الإلكتروني<input type="email" name="email" autocomplete="username" required></label>
  <label>كلمة المرور<input type="password" name="password" autocomplete="current-password" required></label>
  <label class="chk"><input type="checkbox" name="remember" checked> حفظ تسجيل الدخول على هذا الجهاز</label>
  <button type="submit">دخول</button>
  <a href="#" id="resetPw" class="small">نسيت كلمة المرور؟</a>
  <div class="err" id="loginErr"></div>
</form></div>""")

# 3) زر تسجيل الخروج
rep('<div id="capsMini" style="margin-top:10px"></div>',
    '<div id="capsMini" style="margin-top:10px"></div>\n    <button class="ghost sm" id="logoutBtn" style="color:inherit;border-color:currentColor;width:100%;margin-top:10px;display:none">تسجيل الخروج</button>')

# 4) نصوص تخص Claude
rep("افتح النظام من رابطه في Claude وأنت مسجّل الدخول.", "سجّل الدخول من جديد.")
rep("قاعدة بيانات النظام داخل Claude", "قاعدة بيانات Firebase الخاصة بك")
rep('["الذكاء الاصطناعي",!!caps.sample,"التحليل والتقييم واقتراح الرسائل؛ يطلب موافقتك عند أول استخدام"]',
    '["الذكاء الاصطناعي",!!caps.sample,"ينفذه Claude من محادثة المشروع ويكتب النتائج هنا (لا يوجد مفتاح API في الموقع)"]')
rep('"السير الذاتية تُحفظ كملفات أصلية"', '"السير الذاتية تُحفظ داخل قاعدة البيانات (حتى 3 ميجابايت للملف)"')
s = s.replace("الذكاء الاصطناعي غير متاح في هذا العرض", "اطلب التحليل من Claude في محادثة المشروع")
s = s.replace("خدمة الذكاء الاصطناعي غير متاحة في هذا العرض.", "الذكاء الاصطناعي يعمل عن طريق Claude في محادثة المشروع: أرسل له المطلوب.")

# 5) معاينة السيرة: من رابط Claude إلى قارئ الملفات المحلي
rep('link("/_blob/"+cv.assetId,"معاينة")', '`<a href="#" data-file="${esc(cv.assetId)}">معاينة</a>`')

# 6) الإقلاع: Firebase بدل claude.use
boot_old = re.search(r'  const use=n=>window\.claude\?\.use.*?\n  \[caps\.db,caps\.sample,caps\.assets,caps\.downloads,caps\.user\]=await Promise\.all\(.*?\);\n', s, re.S)
if not boot_old:
    sys.exit("boot block not found")
s = s.replace(boot_old.group(0), "  if(!(await siteAuth()))return;\n", 1)

helpers = r'''
/* ================= الموقع المستقل: Firebase ================= */
const FILE_CHUNK=700000,FILE_MAX=3*1024*1024;
function b64(buf){let s="";const b=new Uint8Array(buf);for(let i=0;i<b.length;i+=0x8000)s+=String.fromCharCode.apply(null,b.subarray(i,i+0x8000));return btoa(s)}
function makeFileStore(fs){return{async upload(f){if(f.size>FILE_MAX){const e=new Error("الملف أكبر من 3 ميجابايت");e.code="too-large";throw e}
  const data=b64(await f.arrayBuffer());const id=uid("FILE");const parts=Math.ceil(data.length/FILE_CHUNK)||1;
  for(let i=0;i<parts;i++)await fs.collection("files").doc(id+"_"+i).set({fileId:id,i,data:data.slice(i*FILE_CHUNK,(i+1)*FILE_CHUNK)});
  await fs.collection("files").doc(id).set({id,name:f.name,type:f.type||"application/octet-stream",size:f.size,parts,at:new Date().toISOString()});return{id}},
 async open(id){const m=await fs.collection("files").doc(id).get();if(!m.exists)throw new Error("الملف غير موجود");const meta=m.data();let data="";
  for(let i=0;i<meta.parts;i++){const p=await fs.collection("files").doc(id+"_"+i).get();data+=p.data().data}
  const bin=atob(data),u=new Uint8Array(bin.length);for(let i=0;i<bin.length;i++)u[i]=bin.charCodeAt(i);
  const url=URL.createObjectURL(new Blob([u],{type:meta.type}));const a=document.createElement("a");a.href=url;a.target="_blank";a.rel="noopener";if(!/pdf/.test(meta.type))a.download=meta.name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),60000)}}}
const siteDownloads={async save({filename,data}){const url=URL.createObjectURL(data);const a=document.createElement("a");a.href=url;a.download=filename;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),30000)}};
document.addEventListener("click",async e=>{const a=e.target.closest("[data-file]");if(!a)return;e.preventDefault();try{await caps.assets.open(a.dataset.file)}catch(err){toast("تعذر فتح الملف: "+(err.message||""),"bad")}});
const AUTH_MSG={"auth/invalid-credential":"البريد أو كلمة المرور غير صحيحة","auth/wrong-password":"كلمة المرور غير صحيحة","auth/user-not-found":"لا يوجد حساب بهذا البريد","auth/too-many-requests":"محاولات كثيرة، انتظر قليلًا ثم حاول","auth/network-request-failed":"لا يوجد اتصال بالإنترنت","auth/invalid-email":"البريد غير صالح"};
function siteAuth(){return new Promise(resolve=>{
  if(!window.firebase||!window.FIREBASE_CONFIG||!window.FIREBASE_CONFIG.apiKey){$("#syncState").textContent="إعدادات Firebase غير مكتملة (config.js)";render();return resolve(false)}
  firebase.initializeApp(window.FIREBASE_CONFIG);const auth=firebase.auth();
  const L=$("#login"),F=$("#loginForm"),E=$("#loginErr");
  F.addEventListener("submit",async ev=>{ev.preventDefault();E.textContent="";const fd=new FormData(F);const btn=F.querySelector("button");btn.disabled=true;
    try{await auth.setPersistence(fd.get("remember")?firebase.auth.Auth.Persistence.LOCAL:firebase.auth.Auth.Persistence.SESSION);await auth.signInWithEmailAndPassword(String(fd.get("email")).trim(),String(fd.get("password")))}
    catch(err){E.textContent=AUTH_MSG[err.code]||("تعذر الدخول: "+(err.code||err.message))}btn.disabled=false});
  $("#resetPw").addEventListener("click",async ev=>{ev.preventDefault();const em=String(new FormData(F).get("email")||"").trim();if(!em){E.textContent="اكتب بريدك أولًا ثم اضغط «نسيت كلمة المرور»";return}
    try{await auth.sendPasswordResetEmail(em);E.textContent="أرسلنا رابط إعادة التعيين إلى بريدك."}catch(err){E.textContent=AUTH_MSG[err.code]||err.code}});
  $("#logoutBtn").addEventListener("click",async()=>{await auth.signOut();location.reload()});
  let started=false;
  auth.onAuthStateChanged(u=>{if(!u){L.classList.add("open");$("#logoutBtn").style.display="none";$("#syncState").textContent="غير مسجّل الدخول";return}
    L.classList.remove("open");$("#logoutBtn").style.display="";if(started)return;started=true;
    const fs=firebase.firestore();caps.db=fs;caps.assets=makeFileStore(fs);caps.downloads=siteDownloads;caps.user={uid:u.uid,email:u.email};caps.sample=null;resolve(true)})})}
'''
rep("/* ================= الإقلاع ================= */", helpers + "\n/* ================= الإقلاع ================= */")

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(s, encoding="utf8")
print("built", OUT, len(s))
