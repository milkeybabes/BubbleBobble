"""Enemy introduction guide, computed from the prepared original round descriptors."""
NAMES = {'s0a':'Zen-chan', 's2a':'Mighta', 's5':'Monsta', 's4':'PulPul',
         's1':'Banebou', 's3':'Hidegons', 's2b':'Drunk', 's0b':'Invader'}

def first_appearances(assets, super_mode=False):
    seen = set()
    for n in range(100):
        if super_mode:
            from supermode import descriptor, species as decode
            names = decode(descriptor(assets.level_desc(n))) if n != 99 else []
        else:
            names = assets.level_species(n)
        for species in dict.fromkeys(names):
            if species not in seen:
                seen.add(species)
                yield n+1, species, NAMES[species]

def print_guide(assets, super_mode=False):
    print('Round  Enemy introduction')
    for n, species, name in first_appearances(assets, super_mode):
        print(f'{n:5}  {name} ({species})')
    print('  100  Super Drunk (boss)')
    print('Skel-Monster: timed Hurry Up enemy, not a fixed introduction round.')
