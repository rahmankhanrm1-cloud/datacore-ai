#!/usr/bin/env python3
"""One-time patch: better photo model + built-in video model with 5/10/15s lengths."""

import pathlib
import sys

WORKER = pathlib.Path("worker.js")
INDEX = pathlib.Path("index.html")

WORKER_PAIRS = [
    (
        'const IMAGE_MODEL = "@cf/black-forest-labs/flux-2-klein-4b";\n'
        'const VIDEO_T2V_MODEL = "alibaba/hh1.1-t2v";\n'
        'const VIDEO_I2V_MODEL = "alibaba/hh1.1-i2v";',
        'const IMAGE_MODEL = "@cf/black-forest-labs/flux-2-dev";\n'
        'const IMAGE_MODEL_FAST = "@cf/black-forest-labs/flux-2-klein-4b";\n'
        'const VIDEO_T2V_MODEL = "alibaba/hh1.1-t2v";\n'
        'const VIDEO_I2V_MODEL = "alibaba/hh1.1-i2v";\n'
        'const VIDEO_MAX_SECONDS = 15;',
    ),
    (
        'async function runFlux(env, prompt, sourceBlob = null) {\n'
        '  const fd = new FormData(); fd.append("prompt", prompt); fd.append("width", "1024"); fd.append("height", "1024");\n'
        '  if (sourceBlob) fd.append("input_image_0", sourceBlob, "reference.jpg");\n'
        '  const encoded = new Response(fd);\n'
        '  const r = await env.AI.run(IMAGE_MODEL, { multipart: { body: encoded.body, contentType: encoded.headers.get("content-type") } });\n'
        '  if (!r?.image) throw new Error("Image generation failed.");\n'
        '  return `data:image/jpeg;base64,${r.image}`;\n'
        '}',
        'function runImageModel(env, model, prompt, sourceBlob) {\n'
        '  const fd = new FormData(); fd.append("prompt", prompt); fd.append("width", "1024"); fd.append("height", "1024");\n'
        '  if (sourceBlob) fd.append("input_image_0", sourceBlob, "reference.jpg");\n'
        '  const encoded = new Response(fd);\n'
        '  return env.AI.run(model, { multipart: { body: encoded.body, contentType: encoded.headers.get("content-type") } });\n'
        '}\n'
        'async function runFlux(env, prompt, sourceBlob = null) {\n'
        '  // FLUX.2 [dev] gives realistic faces and fine detail; the distilled klein model stays as a safety net.\n'
        '  let r;\n'
        '  try { r = await runImageModel(env, IMAGE_MODEL, prompt, sourceBlob); }\n'
        '  catch (e) {\n'
        '    console.log("image_model_fallback", String(e?.message || e));\n'
        '    r = await runImageModel(env, IMAGE_MODEL_FAST, prompt, sourceBlob);\n'
        '  }\n'
        '  if (!r?.image) throw new Error("Image generation failed.");\n'
        '  return `data:image/jpeg;base64,${r.image}`;\n'
        '}',
    ),
    (
        'async function generateTextVideo(env, prompt) {\n'
        '  const r = await env.AI.run(VIDEO_T2V_MODEL, { prompt, duration: 5, ratio: "16:9", resolution: "720P", watermark: false });',
        'function videoSeconds(value) {\n'
        '  const n = Math.round(Number(value || 5));\n'
        '  return Number.isFinite(n) ? Math.min(VIDEO_MAX_SECONDS, Math.max(3, n)) : 5;\n'
        '}\n'
        'async function generateTextVideo(env, prompt, duration = 5) {\n'
        '  const r = await env.AI.run(VIDEO_T2V_MODEL, { prompt, duration, ratio: "16:9", resolution: "720P", watermark: false });',
    ),
    (
        'async function generateImageVideo(request, env, file, prompt) {',
        'async function generateImageVideo(request, env, file, prompt, duration = 5) {',
    ),
    (
        '    const r = await env.AI.run(VIDEO_I2V_MODEL, { image: imageUrl, prompt: prompt || "Animate this image naturally with smooth cinematic camera motion.", duration: 5, resolution: "720P", watermark: false });',
        '    const r = await env.AI.run(VIDEO_I2V_MODEL, { image: imageUrl, prompt: prompt || "Animate this image naturally with smooth cinematic camera motion.", duration, resolution: "720P", watermark: false });',
    ),
    (
        '  const intent = !file && form.get("mode") === "photo" ? "image_generate" : detectIntent(prompt, file), metric = metricFor(intent, file), allowed = await checkLimit(env, user, metric);',
        '  // The composer\'s create mode wins over keyword guessing so the chosen model is always used.\n'
        '  const mode = String(form.get("mode") || "");\n'
        '  const intent = mode === "photo" && !file ? "image_generate"\n'
        '    : mode === "video" ? (file && isImage(file) ? "video_i2v" : "video_t2v")\n'
        '    : detectIntent(prompt, file);\n'
        '  const duration = videoSeconds(form.get("duration")), metric = metricFor(intent, file), allowed = await checkLimit(env, user, metric);',
    ),
    (
        '    try { videoUrl = intent === "video_i2v" ? await generateImageVideo(request, env, file, prompt) : await generateTextVideo(env, prompt); }',
        '    try { videoUrl = intent === "video_i2v" ? await generateImageVideo(request, env, file, prompt, duration) : await generateTextVideo(env, prompt, duration); }',
    ),
]

INDEX_PAIRS = [
    (
        '<select id="createMode"><option value="auto">Auto</option><option value="photo">Text to photo</option><option value="video">Text to video \u00b7 Hugging Face</option></select></label>',
        '<select id="createMode"><option value="auto">Auto</option><option value="photo">Text to photo</option><option value="video">Text to video</option></select></label>\n'
        '  <label id="videoLenWrap" style="display:none">Video length <select id="videoDuration"><option value="5">5 seconds</option><option value="10">10 seconds</option><option value="15">15 seconds</option></select></label>',
    ),
    (
        '  input.placeholder = { photo: "Describe the photo you want to create\u2026", video: "Describe your video. Your prompt goes to Lightricks on Hugging Face\u2026" }[createMode.value] || defaultHint;',
        '  const vw = document.getElementById("videoLenWrap");\n'
        '  if (vw) vw.style.display = createMode.value === "video" ? "" : "none";\n'
        '  input.placeholder = { photo: "Describe the photo you want to create\u2026", video: "Describe your video (5\u201315 seconds): subject, action, camera movement, light\u2026" }[createMode.value] || defaultHint;',
    ),
    (
        'async function createTextVideo(prompt) {\n'
        '  const endpoint = "https://lightricks-ltx-video-distilled.hf.space/gradio_api/call/text_to_video";\n'
        '  const data = [prompt, "inconsistent motion, blurry", null, null, 512, 704, "text-to-video", 5, 9, 42, true, 1, true];\n'
        '  const start = await fetch(endpoint, {method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify({data})});\n'
        '  if (!start.ok) throw new Error("The shared video studio is unavailable. Please try again later.");\n'
        '  const {event_id} = await start.json();\n'
        '  if (!event_id) throw new Error("The video job could not start.");\n'
        '  const result = await fetch(endpoint + "/" + encodeURIComponent(event_id), {signal: AbortSignal.timeout(300000)});\n'
        '  if (!result.ok) throw new Error("Could not retrieve the video job.");\n'
        '  const events = (await result.text()).replace(/\\r/g, "").split("\\n\\n");\n'
        '  const completed = events.find(event => event.startsWith("event: complete\\n"));\n'
        '  if (!completed) throw new Error("The video studio could not finish this request. Its shared GPU quota may be busy.");\n'
        '  const payload = JSON.parse(completed.split("\\n").find(line => line.startsWith("data:")).slice(5));\n'
        '  const url = new URL(payload[0].video.url);\n'
        '  if (url.origin !== new URL(endpoint).origin) throw new Error("Unexpected video host.");\n'
        '  return {type:"video", reply:"Your generated video", videoUrl:url.href};\n'
        '}\n\n',
        '',
    ),
    (
        'if(createMode.value!=="auto" && file){alert("Remove the attachment for text-only generation, or choose Auto to use it.");return}',
        'if(createMode.value==="photo" && file){alert("Remove the attachment for text-to-photo, or choose Auto to use and edit the image.");return}',
    ),
    (
        'if(createMode.value==="photo")fd.append("mode","photo");fd.append("model",document.getElementById("chatModel").value);if(file)fd.append("file",file,file.name);let d=createMode.value==="video"?await createTextVideo(prompt):await api("/api/ai",{method:"POST",headers:headers(),body:fd});',
        'if(createMode.value==="photo")fd.append("mode","photo");if(createMode.value==="video"){fd.append("mode","video");fd.append("duration",document.getElementById("videoDuration").value)}fd.append("model",document.getElementById("chatModel").value);if(file)fd.append("file",file,file.name);let d=await api("/api/ai",{method:"POST",headers:headers(),body:fd});',
    ),
    (
        '<button class="chip" id="freeVideoBtn">Photo to video \u00b7 Free GPU</button>',
        '<button class="chip" id="freeVideoBtn">\U0001f3ac Free backup video studio</button>',
    ),
    (
        '<div class="modalhead"><h2>Photo to video</h2><button class="iconbtn closeModal" aria-label="Close">\u00d7</button></div>\n'
        ' <p>Choose a photo in the Hugging Face Space below, enter your prompt, set Duration to 5 seconds, and select Generate Video. Shared GPU availability and quotas apply.</p>',
        '<div class="modalhead"><h2>Free backup video studio</h2><button class="iconbtn closeModal" aria-label="Close">\u00d7</button></div>\n'
        ' <p>If the built-in video model is unavailable, this free shared studio still works: choose a photo, enter your prompt, set Duration to 5 seconds, and select Generate Video. Shared GPU availability and quotas apply.</p>',
    ),
]


def patch(path, pairs):
    text = path.read_text(encoding="utf-8")
    for old, new in pairs:
        found = text.count(old)
        if found != 1:
            sys.exit(f"{path.name}: expected exactly 1 match, found {found} for:\n{old[:120]}")
        text = text.replace(old, new)
    path.write_text(text, encoding="utf-8")
    print(f"{path.name}: {len(pairs)} replacements applied")


patch(WORKER, WORKER_PAIRS)
patch(INDEX, INDEX_PAIRS)
