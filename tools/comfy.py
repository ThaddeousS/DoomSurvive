"""The local ComfyUI, for the art tools: pictures with Z-Image Turbo, models with TRELLIS.2, music with ACE-Step 1.5,
sound effects with Stable Audio 3 Small-SFX.

Standard library only. ComfyUI has to be running (COMFY_URL, default http://127.0.0.1:8188).
Models used, all free for commercial use: Z-Image Turbo + its Fun ControlNet Union 2.1 (Apache 2.0), BiRefNet
(MIT), TRELLIS.2 (MIT; its DINOv3 image encoder: Meta's DINOv3 licence, commercial use allowed), ACE-Step 1.5 (MIT; its
text encoder and 5 Hz LM are from Qwen3 0.6B / 1.7B, Apache 2.0; generated music may be used commercially; files:
Comfy-Org/ACE-Step-1.5 on Hugging Face), Stable Audio 3 Small-SFX (Stability AI Community License: free commercial use
only under USD 1M annual revenue, an Enterprise licence above that; outputs are ours; its T5Gemma text encoder: Gemma Terms
of Use; files: Comfy-Org/stable-audio-3).

  picture(prompt, ...)   text to image; control = a depth map or other ready-made map to follow, source + denoise =
                         redraw a picture
  cutout(path)           the subject on transparency
  model(path, ...)       a picture of one thing -> .glb files: a dense one (figure=True: with a colour per vertex), and a light one
                         (from the 512 stage: the props end up at 2.6 pixels per map unit, so more would be lost)
  sfx(prompt, ...)       text to a sound effect -> FLAC bytes (44.1 kHz stereo; tools/generate/gen_sfx.py makes game sounds of it)
  music(tags, ...)       text to music -> FLAC bytes (MUSIC_GRAPH: the same graph as ComfyUI's own ACE-Step 1.5 template)
  text(prompt, ...)      a local language model's answer (Qwen3.5-9B, Apache 2.0, int8, files: Comfy-Org/Qwen3.5;
                         ComfyUI's own Generate Text node) -> str; tools/localcode.py asks it for code
All return / write PNG, GLB or FLAC bytes (text: a string); nothing here touches the game's files.
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

URL = os.environ.get("COMFY_URL", "http://127.0.0.1:8188").rstrip("/")
TIMEOUT = 1200


def request(path, data=None, kind="application/json"):
    req = urllib.request.Request(URL + path, data=data)
    if data is not None:
        req.add_header("Content-Type", kind)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError("ComfyUI %d: %s" % (e.code, e.read().decode("utf-8", "replace")[:2000])) from None


def upload(path):
    mark = uuid.uuid4().hex
    name = "art_%s_%s" % (mark[:8], os.path.basename(path))
    body = (('--%s\r\nContent-Disposition: form-data; name="image"; filename="%s"\r\nContent-Type: image/png\r\n\r\n'
             % (mark, name)).encode() + open(path, "rb").read() + ("\r\n--%s--\r\n" % mark).encode())
    r = json.loads(request("/upload/image", body, "multipart/form-data; boundary=" + mark))
    return "/".join(p for p in (r.get("subfolder", ""), r["name"]) if p)


def node(kind, **inputs):
    return {"class_type": kind, "inputs": inputs}


def run(graph):
    """Queue a graph, wait; returns its outputs by node."""
    pid = json.loads(request("/prompt", json.dumps({"prompt": graph, "client_id": "art"}).encode()))["prompt_id"]
    start = time.time()
    while time.time() - start < TIMEOUT:
        hist = json.loads(request("/history/" + pid))
        if pid in hist:
            h = hist[pid]
            if h["status"]["status_str"] != "success":
                raise RuntimeError("ComfyUI failed: %s" % [m[1].get("exception_message") for m in h["status"]["messages"]
                                                          if m[0] == "execution_error"])
            return h["outputs"]
        time.sleep(0.5)
    raise RuntimeError("ComfyUI timed out")


def fetch(entry):
    return request("/view?" + urllib.parse.urlencode({"filename": entry["filename"], "subfolder": entry.get("subfolder", ""),
                                                      "type": entry.get("type", "output")}))


def picture(prompt, width=1024, height=1024, seed=1, steps=8, control=None, strength=0.8, end=1.0, source=None, denoise=0.7,
            tiling=False):
    g = {"u": node("UNETLoader", unet_name="z_image_turbo_fp8_e4m3fn.safetensors", weight_dtype="default"),
         "c": node("CLIPLoader", clip_name="qwen_3_4b.safetensors", type="lumina2", device="default"),
         "v": node("VAELoader", vae_name="ae.safetensors"),
         "m": node("ModelSamplingAuraFlow", model=["u", 0], shift=3.0),
         "p": node("CLIPTextEncode", text=prompt, clip=["c", 0]),
         "n": node("ConditioningZeroOut", conditioning=["p", 0]),
         "l": node("EmptySD3LatentImage", width=width, height=height, batch_size=1)}
    unet = ["m", 0]
    if control:
        g["ci"] = node("LoadImage", image=upload(control))
        g["cp"] = node("ModelPatchLoader", name="Z-Image-Turbo-Fun-Controlnet-Union-2.1.safetensors")
        g["cn"] = node("ZImageFunControlnet", model=unet, model_patch=["cp", 0], vae=["v", 0], strength=strength,
                       image=["ci", 0])
        unet = ["cn", 0]
    latent = ["l", 0]
    if source:
        g["si"] = node("LoadImage", image=upload(source))
        g["l"] = node("VAEEncode", pixels=["si", 0], vae=["v", 0])
    g["k"] = node("KSampler", seed=seed, steps=steps, cfg=1.0, sampler_name="res_multistep", scheduler="simple",
                  denoise=denoise if source else 1.0, model=unet, positive=["p", 0], negative=["n", 0], latent_image=latent)
    g["d"] = node("VAEDecode", samples=["k", 0], vae=["v", 0])
    g["o"] = node("PreviewImage", images=["d", 0])          # ComfyUI's temp folder, not the user's output
    return fetch(run(g)["o"]["images"][0])


def cutout(path):
    g = {"i": node("LoadImage", image=upload(path)),
         "b": node("BiRefNetRMBG", image=["i", 0], model="BiRefNet-general", sensitivity=1.0, mask_blur=0, mask_offset=0,
                   invert_output=False, refine_foreground=True, background="Alpha", background_color="#222222"),
         "o": node("PreviewImage", images=["b", 0])}
    return fetch(run(g)["o"]["images"][0])


def model(path, name, faces=3000, dense=150000, seed=42, figure=False):
    """path: the thing on black, square. Returns bytes: a dense .glb (the true
    surface), a light .glb with UVs, and the colour, metallic and roughness pictures on those UVs.
    figure: only the dense .glb, with a colour per vertex (what make_zombies.py / make_spider.py pose and draw)."""
    def sample(mod, cond, latent, steps, cfg, scheduler="normal"):
        return node("KSampler", model=mod, positive=[cond, 0], negative=[cond, 1], latent_image=latent, seed=seed, steps=steps,
                    cfg=cfg, sampler_name="euler", scheduler=scheduler, denoise=1.0)
    g = {"u": node("UNETLoader", unet_name="trellis_2_int8_convrot.safetensors", weight_dtype="default"),
         "cv": node("CLIPVisionLoader", clip_name="dino_v3_vit_l.safetensors"),
         "sv": node("VAELoader", vae_name="trellis_2_shape_vae_bf16.safetensors"),
         "tv": node("VAELoader", vae_name="trellis_2_texture_vae_bf16.safetensors"),
         "im": node("LoadImage", image=upload(path)),
         "c": node("Trellis2Conditioning", clip_vision_model=["cv", 0], image=["im", 0]),
         "o1": node("CFGOverride", model=["u", 0], cfg=1.0, start_percent=.667, end_percent=1.0),
         "r1": node("RescaleCFG", model=["o1", 0], multiplier=.7),
         "m1": node("ModelSamplingSD3", model=["r1", 0], shift=5.0),
         "e": node("EmptyTrellis2LatentStructure", batch_size=1),
         "k1": sample(["m1", 0], "c", ["e", 0], 12, 7.5),
         "vx": node("VaeDecodeStructureTrellis2", samples=["k1", 0], vae=["sv", 0], resolution="32"),
         "s": node("Trellis2ShapeStage", positive=["c", 0], negative=["c", 1], voxel=["vx", 0]),
         "o2": node("CFGOverride", model=["u", 0], cfg=1.0, start_percent=.769, end_percent=1.0),
         "r2": node("RescaleCFG", model=["o2", 0], multiplier=.5),
         "k2": sample(["r2", 0], "s", ["s", 2], 20, 7.5),
         "ms": node("VaeDecodeShapeTrellis", samples=["k2", 0], vae=["sv", 0]),
         "t": node("Trellis2TextureStage", positive=["s", 0], negative=["s", 1], shape_latent=["k2", 0]),
         "k4": sample(["u", 0], "t", ["t", 2], 12, 1.0),
         "tc": node("VaeDecodeTextureTrellis", samples=["k4", 0], vae=["tv", 0], shape_subdivides=["ms", 1]),
         "d": node("DecimateMesh", mesh=["ms", 0], target_face_count=dense, placement_mode="midpoint"),
         "o": node("SaveGLB", mesh=["d", 0], filename_prefix="art/%s_dense" % name),
         # one clean skin first: the raw mesh has double walls, which can't be reduced far
         "rm": node("RemeshMesh", **{"mesh": ["ms", 0], "resolution": 320, "sign_mode": "solid", "sign_mode.fill": 20.0,
                                     "sign_mode.qef": True,
                                     "band": 1.0, "project_back": 0.0, "fix_poles": False, "smooth_iters": 0,
                                     "drop_small_components": 0.01, "precluster_max_verts": 2000000}),
         "d2": node("DecimateMesh", **{"mesh": ["rm", 0], "target_face_count": faces, "placement_mode": "qem",
                                       "placement_mode.line_quadric_weight": 0.0,
                                       "placement_mode.feature_edge_quadric_weight": 20.0,
                                       "placement_mode.feature_edge_min_dihedral_deg": 30.0,
                                       "placement_mode.clamp_v_to_edge": True}),
         "uw": node("UnwrapMesh", mesh=["d2", 0], segmenter="pec", resolution=1536, padding=2, weld_distance=0.0),
         "bk": node("BakeTextureFromVoxel", mesh=["uw", 0], voxel_colors=["tc", 0], texture_size=1536,
                    reference_mesh=["d", 0]),
         "oc": node("PreviewImage", images=["bk", 0]), "om": node("PreviewImage", images=["bk", 1]), "or": node("PreviewImage", images=["bk", 2]),
         "o3": node("SaveGLB", mesh=["uw", 0], filename_prefix="art/%s_light" % name)}
    if figure:
        g["pm"] = node("PaintMesh", mesh=["d", 0], voxel_colors=["tc", 0])
        g["o"]["inputs"]["mesh"] = ["pm", 0]
        for k in ("rm", "d2", "uw", "bk", "oc", "om", "or", "o3"):
            del g[k]
    out = run(g)

    def glb(n):
        for v in out[n].values():
            if isinstance(v, list) and v and isinstance(v[0], dict) and "filename" in v[0]:
                return fetch(v[0])
        raise RuntimeError("no .glb from ComfyUI: %s" % out[n])
    if figure:
        return glb("o")
    return glb("o"), glb("o3"), fetch(out["oc"]["images"][0]), fetch(out["om"]["images"][0]), fetch(out["or"]["images"][0])


def free():
    """Unloads the models ComfyUI keeps in video memory: with Z-Image's still there TRELLIS.2 crawls, and the other way
    round. Only when nobody else's job is waiting."""
    q = json.loads(request("/queue"))
    if not q["queue_running"] and not q["queue_pending"]:
        request("/free", b'{"unload_models": true, "free_memory": true}')
        time.sleep(3)


# ACE-Step 1.5 turbo, with the 1.7B LM (the template's 4B needs 8 GB more than a 12 GB card has beside the rest)
MUSIC_MODELS = {"unet": "acestep_v1.5_turbo.safetensors", "clip1": "qwen_0.6b_ace15.safetensors",
                "clip2": "qwen_1.7b_ace15.safetensors", "vae": "ace_1.5_vae.safetensors"}


def music_graph(tags, lyrics="", seconds=60.0, bpm=120, key="E minor", meter=4, seed=1, steps=8, language="en", lm=True):
    """The ComfyUI graph (API format). tags: the style in words (genre, instruments, mood, tempo feel);
    lyrics: "" or "[Instrumental]" for none, else lines with [verse] / [chorus] markers; lm: the 5 Hz LM plans the song first
    (slower, better)."""
    return {
        "u": node("UNETLoader", unet_name=MUSIC_MODELS["unet"], weight_dtype="default"),
        "m": node("ModelSamplingAuraFlow", model=["u", 0], shift=3.0),
        "c": node("DualCLIPLoader", clip_name1=MUSIC_MODELS["clip1"], clip_name2=MUSIC_MODELS["clip2"], type="ace", device="default"),
        "v": node("VAELoader", vae_name=MUSIC_MODELS["vae"]),
        "p": node("TextEncodeAceStepAudio1.5", clip=["c", 0], tags=tags, lyrics=lyrics or "[Instrumental]", seed=seed, bpm=bpm,
                  duration=float(seconds), timesignature=str(meter), language=language, keyscale=key, generate_audio_codes=lm,
                  cfg_scale=2.0, temperature=0.85, top_p=0.9, top_k=0, min_p=0.0),
        "n": node("ConditioningZeroOut", conditioning=["p", 0]),
        "l": node("EmptyAceStep1.5LatentAudio", seconds=float(seconds), batch_size=1),
        "k": node("KSampler", model=["m", 0], positive=["p", 0], negative=["n", 0], latent_image=["l", 0], seed=seed, steps=steps,
                  cfg=1.0, sampler_name="euler", scheduler="simple", denoise=1.0),
        "d": node("VAEDecodeAudio", samples=["k", 0], vae=["v", 0]),
        "o": node("PreviewAudio", audio=["d", 0]),            # ComfyUI's temp folder, not the user's output
    }


def music(tags, **options):
    """Text to music: FLAC bytes. Options: see music_graph."""
    return fetch(run(music_graph(tags, **options))["o"]["audio"][0])


# Stable Audio 3 Small-SFX: the distilled one (8 steps, cfg 1), as in ComfyUI's own Stable Audio 3 templates
SFX_MODELS = {"ckpt": "stable_audio_3_small_sfx.safetensors", "clip": "t5gemma_b_b_ul2.safetensors"}


def sfx_graph(prompt, seconds=3.0, seed=1, steps=8):
    """The ComfyUI graph (API format). prompt: the sound in words: source, material, space (close / distant, dry /
    reverberant), how it evolves; it may end with "Length: N seconds" like the model's training captions."""
    return {
        "k": node("CheckpointLoaderSimple", ckpt_name=SFX_MODELS["ckpt"]),
        "c": node("CLIPLoader", clip_name=SFX_MODELS["clip"], type="stable_audio", device="default"),
        "p": node("CLIPTextEncode", clip=["c", 0], text=prompt),
        "n": node("CLIPTextEncode", clip=["c", 0], text=""),
        "l": node("EmptyLatentAudio", seconds=float(seconds), batch_size=1),
        "s": node("KSampler", model=["k", 0], positive=["p", 0], negative=["n", 0], latent_image=["l", 0], seed=seed, steps=steps,
                  cfg=1.0, sampler_name="lcm", scheduler="simple", denoise=1.0),
        "d": node("VAEDecodeAudio", samples=["s", 0], vae=["k", 2]),
        "o": node("PreviewAudio", audio=["d", 0]),             # ComfyUI's temp folder, not the user's output
    }


def sfx(prompt, **options):
    """Text to a sound effect: FLAC bytes. Options: see sfx_graph."""
    return fetch(run(sfx_graph(prompt, **options))["o"]["audio"][0])


# Qwen3.5-9B (int8; the bf16 file is 19 GB, more than a 12 GB card holds), run by ComfyUI's core Generate Text node
TEXT_MODEL = "qwen3.5_9b_int8_convrot.safetensors"


def text_graph(prompt, system="", max_tokens=4096, temperature=0.7, seed=1, thinking=False, model=TEXT_MODEL):
    """The ComfyUI graph (API format): CLIPLoader -> Generate Text -> Preview Any (whose ui text is the answer).
    Sampling as Qwen recommends for Qwen3.5 (no thinking: temperature 0.7, top_p 0.8, top_k 20, presence penalty 1.5;
    thinking: 1.0 / 0.95 / 20 / 1.5): lower, without the penalty, it falls into loops. temperature 0 = greedy."""
    gen = dict(clip=["c", 0], prompt=prompt, max_length=int(max_tokens), thinking=bool(thinking), use_default_template=True,
               mtp="auto")
    if temperature > 0:
        gen.update({"sampling_mode": "on", "sampling_mode.temperature": float(temperature), "sampling_mode.top_k": 20,
                    "sampling_mode.top_p": 0.95 if thinking else 0.8, "sampling_mode.min_p": 0.0,
                    "sampling_mode.repetition_penalty": 1.0, "sampling_mode.presence_penalty": 1.5,
                    "sampling_mode.seed": int(seed)})
    else:
        gen["sampling_mode"] = "off"
    g = {"c": node("CLIPLoader", clip_name=model, type="stable_diffusion", device="default"),
         "t": node("TextGenerateV2", **gen),
         "o": node("PreviewAny", source=["t", 0])}
    if system:
        g["s"] = node("PrimitiveStringMultiline", value=system)
        g["t"]["inputs"]["system_prompt"] = ["s", 0]
    return g


def text(prompt, **options):
    """A local language model's answer to prompt (str). Options: see text_graph."""
    out = run(text_graph(prompt, **options))["o"]["text"]
    return "".join(out) if isinstance(out, list) else out
