import base64, json, sys, urllib.request, pathlib
out = pathlib.Path(__file__).resolve().parent / "candidates"
P = [
 ("a", "krea-2-turbo", "Cute 3D rendered character avatar of the ancient Greek philosopher Aristotle, head and shoulders, big friendly round face, gentle smile, closed happy eyes, fluffy curly white beard and hair made of tiny soft round balls, smooth matte clay material, soft pastel lilac and peach palette, minimalist, centered, soft studio lighting, subtle soft shadow, plain off-white background, Pixar-like toy figure, app icon"),
 ("b", "krea-2-turbo", "Minimalist 3D app icon: a cute smiling Aristotle face avatar built entirely from glossy round spheres and dots, white curly beard of small pearl spheres, rosy cheeks, simple dot eyes, soft gradient lavender to sky blue background, clean modern design, soft global illumination, octane render, centered, rounded"),
 ("c", "z-image-turbo", "Cute 3D avatar of Aristotle, chibi style, round head, kind smile, white curly beard of soft round dots, laurel wreath, soft pastel colors, glossy plastic toy material, minimalist, plain soft cream background, studio lighting, centered portrait, app icon"),
 ("d", "krea-2-turbo", "Adorable 3D Aristotle face avatar, soft inflated rounded shapes, white bubbly beard and eyebrows made of soft dots, warm smile, little laurel wreath in mint green, frosted glass and soft clay materials, pastel lilac background with soft glow, minimalist modern tech brand mascot, centered, front view"),
]
for tag, model, prompt in P:
    for i in range(2):
        body = {"prompt": prompt, "model": model, "size": "1024x1024", "n": 1}
        req = urllib.request.Request("http://127.0.0.1:8092/v1/images/generations", json.dumps(body).encode(), {"Content-Type": "application/json"})
        d = json.load(urllib.request.urlopen(req, timeout=600))
        (out / f"{tag}{i+1}.png").write_bytes(base64.b64decode(d["data"][0]["b64_json"]))
        print(tag, i+1, d.get("elapsed_sec"), flush=True)
