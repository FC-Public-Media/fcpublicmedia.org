# images

Bay 1's image models, as their labs published them, beside the language models' spread (`../models/`). One
file a model: its repository pinned to a revision, and every file it loads with its size and hash, read from
Hugging Face's API, never typed.

`fcpm image` ([`../image.py`](../image.py)) takes an order (a prompt, how many shots, a seed, a size, a model)
and keeps a sealed folder: `order.json`, a PNG a shot (seed after seed, each carrying its prompt, model and
seed), `record.json` (the revision, timings, peak card memory) and `SHA256SUMS`, as `post` seals its
steps. The same order, seed and revision give the same pictures. `order FILE` takes the order as JSON, for
whatever hands one over.

The card is shared with `fcpm model`: an order refuses to start when the card has too little free, and says
what holds it.
