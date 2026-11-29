# images

Bay 1's image models, as their labs published them, beside the language models' spread (`../models/`). One
file a model: its repository pinned to a revision, and every file it loads with its size and hash, read from
Hugging Face's API, never typed.

`fcpm image` ([`../image.py`](../image.py)) takes an order (a prompt, how many shots, a seed, a size, a model,
who it is for) and makes it a post take ([`troves/post`](../../../troves/post/README.md)): `route.json`, the
order as `0-source`, and `1-image` (a PNG a shot, seed after seed, each carrying its prompt, model and seed;
`record.json` with the revision, timings and peak card memory), each sealed. Then it lands on digitization as
post delivers, with this bay's post key: the landing keeping it is the proof it was made. What could not land
waits; `fcpm image deliver` tries again, and `status` names it. A later step (an upscale) is `2-<step>` in the
same take. The same order, seed and revision give the same pictures.

The card is shared with `fcpm model`: an order refuses to start when the card has too little free, and says
what holds it.
