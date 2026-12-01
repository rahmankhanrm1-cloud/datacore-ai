#!/usr/bin/env python3
"""Add a spoken voice track to generated videos.

The video models are silent, so a text-to-speech model speaks the voice line and
the page offers play-together, MP3 download, and a single saved file.
Every replacement must match exactly once; otherwise nothing is written.
"""
import sys

WORKER = [
    (
        'const VIDEO_MAX_SECONDS = 15;',
        'const VIDEO_MAX_SECONDS = 15;\n'
        'const VOICE_MODEL = "@cf/deepgram/aura-2-en";\n'
        'const VOICE_MODEL_FALLBACK = "@cf/deepgram/aura-1";\n'
        'const VOICE_MAX_CHARS = 600;',
    ),
    (
        'function base64Bytes(bytes) { return btoa(String.fromCharCode(...new Uint8Array(bytes))); }',
        'function base64Bytes(bytes) { return btoa(String.fromCharCode(...new Uint8Array(bytes))); }\n'
        'function base64FromBuffer(buffer) {\n'
        '  const bytes = new Uint8Array(buffer); let out = "";\n'
        '  for (let i = 0; i < bytes.length; i += 8192) out += String.fromCharCode(...bytes.subarray(i, i + 8192));\n'
        '  return btoa(out);\n'
        '}',
    ),
    (
        'async function decrementVideoCredit(env, userId) {',
        'function voiceText(value) { return String(value || "").replace(/\\s+/g, " ").trim().slice(0, VOICE_MAX_CHARS); }\n'
        'async function runVoiceModel(env, model, text, speaker) {\n'
        '  const r = await env.AI.run(model, { text, speaker, encoding: "mp3" }, { returnRawResponse: true });\n'
        '  if (r instanceof Response) {\n'
        '    if (!r.ok) throw new Error(`Voice model failed (${r.status}).`);\n'
        '    return `data:audio/mpeg;base64,${base64FromBuffer(await r.arrayBuffer())}`;\n'
        '  }\n'
        '  const audio = r?.audio || r?.result?.audio || r?.response;\n'
        '  if (typeof audio !== "string" || !audio) throw new Error("Voice model returned no audio.");\n'
        '  return `data:audio/mpeg;base64,${audio}`;\n'
        '}\n'
        'async function generateVoice(env, text, speaker) {\n'
        '  // The video models are silent, so the narration is spoken by a separate text-to-speech model.\n'
        '  const t = voiceText(text); if (!t) return null;\n'
        '  const voice = String(speaker || "").trim().toLowerCase() || "luna";\n'
        '  try { return await runVoiceModel(env, VOICE_MODEL, t, voice); }\n'
        '  catch (e) {\n'
        '    console.log("voice_model_fallback", String(e?.message || e));\n'
        '    return await runVoiceModel(env, VOICE_MODEL_FALLBACK, t, voice);\n'
        '  }\n'
        '}\n'
        'async function persistVideo(env, url, origin) {\n'
        '  // Keep a same-origin copy so the clip stays playable, downloadable and readable for audio mixing.\n'
        '  try {\n'
        '    const r = await fetch(url);\n'
        '    if (!r.ok) throw new Error(`video fetch ${r.status}`);\n'
        '    const type = r.headers.get("content-type") || "video/mp4";\n'
        '    const length = Number(r.headers.get("content-length") || 0);\n'
        '    if (length > 40 * 1024 * 1024) throw new Error("video too large to copy");\n'
        '    const key = `videos/${crypto.randomUUID()}.mp4`;\n'
        '    await env.FILES.put(key, await r.arrayBuffer(), { httpMetadata: { contentType: type } });\n'
        '    return `${origin}/api/public-file/${encodeURIComponent(key)}`;\n'
        '  } catch (e) { console.log("video_persist_failed", String(e?.message || e)); return null; }\n'
        '}\n'
        'async function decrementVideoCredit(env, userId) {',
    ),
    (
        '    if (!isAdminUser(env, user)) await decrementVideoCredit(env, user.id); await storeMessage(env, user.id, "assistant", "video", "Generated video.");\n'
        '    return json(request, { ok: true, type: "video", intent, reply: "Here is your generated video.", videoUrl });',
        '    videoUrl = (await persistVideo(env, videoUrl, new URL(request.url).origin)) || videoUrl;\n'
        '    // The video model itself is silent; the spoken part is produced by a text-to-speech model.\n'
        '    const narration = voiceText(form.get("narration") || form.get("voiceText") || "");\n'
        '    let voiceUrl = null, voiceError = null;\n'
        '    if (narration) {\n'
        '      try { voiceUrl = await generateVoice(env, narration, form.get("voice")); }\n'
        '      catch (e) { voiceError = String(e?.message || e); console.log("voiceover_failed", voiceError); }\n'
        '    }\n'
        '    if (!isAdminUser(env, user)) await decrementVideoCredit(env, user.id); await storeMessage(env, user.id, "assistant", "video", voiceUrl ? "Generated video with voice." : "Generated video.");\n'
        '    return json(request, { ok: true, type: "video", intent, reply: voiceUrl ? "Here is your video with the voice track." : "Here is your generated video.", videoUrl, voiceUrl, voiceText: narration, voiceError });',
    ),
    (
        '"text-video","image-video","pwa"',
        '"text-video","image-video","video-voice","pwa"',
    ),
]

PAGE = [
    (
        '  <label id="videoLenWrap" style="display:none">Video length <select id="videoDuration"><option value="5">5 seconds</option><option value="10">10 seconds</option><option value="15">15 seconds</option></select></label>',
        '  <label id="videoLenWrap" style="display:none">Video length <select id="videoDuration"><option value="5">5 seconds</option><option value="10">10 seconds</option><option value="15">15 seconds</option></select></label>\n'
        '  <label id="videoVoiceWrap" style="display:none">Voice <select id="videoVoice"><option value="luna">Luna (female)</option><option value="asteria">Asteria (female)</option><option value="orion">Orion (male)</option><option value="zeus">Zeus (male)</option></select></label>\n'
        '  <label id="videoNarrationWrap" style="display:none">Voice line <input id="videoNarration" maxlength="600" style="min-width:230px" placeholder="What should the voice say? (leave empty for silent)"></label>',
    ),
    (
        '  const vw = document.getElementById("videoLenWrap");\n'
        '  if (vw) vw.style.display = createMode.value === "video" ? "" : "none";',
        '  const isVideo = createMode.value === "video";\n'
        '  ["videoLenWrap","videoVoiceWrap","videoNarrationWrap"].forEach(id=>{const el=document.getElementById(id);if(el)el.style.display=isVideo?"":"none"});',
    ),
    (
        'if(createMode.value==="video"){fd.append("mode","video");fd.append("duration",document.getElementById("videoDuration").value)}',
        'if(createMode.value==="video"){fd.append("mode","video");fd.append("duration",document.getElementById("videoDuration").value);fd.append("voice",document.getElementById("videoVoice").value);let narr=(document.getElementById("videoNarration").value||"").trim();if(narr)fd.append("narration",narr)}',
    ),
    (
        'else if(d.type==="video")history[idx]={role:"assistant",kind:"video",content:d.reply,url:d.videoUrl};',
        'else if(d.type==="video")history[idx]={role:"assistant",kind:"video",content:d.voiceUrl?(d.reply+(d.voiceText?" \u2014 voice: \u201c"+d.voiceText+"\u201d":"")):(d.voiceError?d.reply+" (voice could not be added: "+d.voiceError+")":d.reply+" \u2014 no voice line was typed, so this clip is silent"),url:d.videoUrl,voiceUrl:d.voiceUrl||null,voiceText:d.voiceText||""};',
    ),
    (
        'function render(){messages.innerHTML="";',
        'function downloadVoice(url){downloadUrl(url,"datacore-ai-voice.mp3")}\n'
        'function playWithVoice(v,a){if(!v||!a)return;v.currentTime=0;a.currentTime=0;v.play();a.play();v.onplay=()=>{if(a.paused)a.play()};v.onpause=()=>a.pause();v.onseeked=()=>{a.currentTime=v.currentTime}}\n'
        'async function saveVideoWithVoice(v,voice,button){const label=button.textContent;try{if(!window.MediaRecorder||!v.captureStream)throw new Error("This browser cannot save a merged file. Use the video player and the voice download instead.");button.disabled=true;button.textContent="Saving\u2026";const[vb,ab]=await Promise.all([fetch(v.src).then(r=>r.blob()),fetch(voice).then(r=>r.blob())]);const ac=new AudioContext(),dest=ac.createMediaStreamDestination(),el=document.createElement("video");el.src=URL.createObjectURL(vb);el.muted=true;el.playsInline=true;await new Promise((ok,bad)=>{el.onloadedmetadata=ok;el.onerror=bad});const a=new Audio(URL.createObjectURL(ab));ac.createMediaElementSource(a).connect(dest);const st=el.captureStream(),rec=new MediaRecorder(new MediaStream([...st.getVideoTracks(),...dest.stream.getAudioTracks()]),{mimeType:MediaRecorder.isTypeSupported("video/webm;codecs=vp9,opus")?"video/webm;codecs=vp9,opus":"video/webm"}),ch=[];rec.ondataavailable=e=>{if(e.data.size)ch.push(e.data)};const stop=new Promise(ok=>rec.onstop=ok);rec.start(1000);await el.play();await a.play();await new Promise(ok=>{el.onended=ok;setTimeout(ok,Math.min(70,(el.duration||15)+8)*1000)});rec.stop();await stop;ac.close();downloadUrl(URL.createObjectURL(new Blob(ch,{type:"video/webm"})),"datacore-video-with-voice.webm")}catch(e){alert(e.message||"Could not save the video with voice.")}finally{button.disabled=false;button.textContent=label}}\n'
        'function render(){messages.innerHTML="";',
    ),
    (
        '}else if(m.kind==="video"&&m.url){let c=document.createElement("div");c.className="bubble videocard";c.innerHTML=`<p>${esc(m.content||"Video result")}</p><video controls playsinline src="${esc(m.url)}"></video>`;w.appendChild(c);let ac=document.createElement("div");ac.className="actions";ac.appendChild(btn("Open video",()=>window.open(m.url,"_blank")));w.appendChild(ac)}',
        '}else if(m.kind==="video"&&m.url){let c=document.createElement("div");c.className="bubble videocard";c.innerHTML=`<p>${esc(m.content||"Video result")}</p><video controls playsinline data-main-video src="${esc(m.url)}"></video>${m.voiceUrl?`<audio controls src="${esc(m.voiceUrl)}" style="width:100%;margin-top:8px"></audio>`:""}`;w.appendChild(c);let vTag=c.querySelector("[data-main-video]"),ac=document.createElement("div");ac.className="actions";ac.appendChild(btn("Open video",()=>window.open(m.url,"_blank")));if(m.voiceUrl){ac.appendChild(btn("\u25b6 Play with voice",()=>playWithVoice(vTag,c.querySelector("audio"))));ac.appendChild(btn("Download voice",()=>downloadVoice(m.voiceUrl)));ac.appendChild(btn("Save video with voice",e=>saveVideoWithVoice(vTag,m.voiceUrl,e.target)))}w.appendChild(ac)}',
    ),
]


def apply(path, pairs):
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    for old, new in pairs:
        count = text.count(old)
        if count != 1:
            raise SystemExit(f"{path}: expected 1 match, found {count} for: {old[:70]!r}")
        text = text.replace(old, new)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    print(f"{path}: {len(pairs)} replacements applied")


apply("worker.js", WORKER)
apply("index.html", PAGE)
sys.exit(0)
