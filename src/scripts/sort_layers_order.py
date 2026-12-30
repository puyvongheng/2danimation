# Sort layers: Backgrounds bottom -> Characters middle -> Text/FX top
def _rank(lyr):
    n = lyr.name.lower()
    if any(k in n for k in ('bg', 'sky', 'ground', 'floor')):
        return 0
    if isinstance(lyr, (ParticleLayer, TextLayer)):
        return 2
    return 1
doc.layers.sort(key=_rank)
print(f'Sorted {len(doc.layers)} layers!')
