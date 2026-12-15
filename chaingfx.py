"""Main Z80 45F1: per-player chain award and three moving sprite groups.
46AA BCD score table, 46B8 sound table, 46BF picture table. The final
saturated entry is 0001 BCD (10 points), as encoded, not an inferred award.
"""
POINTS = (2000, 4000, 8000, 16000, 32000, 64000, 10)
SOUNDS = (0x26, 0x26, 0x26, 0x27, 0x27, 0x27, 0x27)
PICTURES = ((0xCC,0xC4,0), (0xD0,0xC4,0), (0xD4,0xC4,0),
            (0xD8,0xDC,0xE0), (0xE4,0xE8,0xE0), (0xEC,0xF0,0xE0),
            (0xF4,0xF8,0xFC))

def advance(game):
    for owner, fx in list(game.chain_scores.items()):
        fx['age'] += 1
        if fx['age'] >= 90:
            del game.chain_scores[owner]
        else:
            fx['y'] = (fx['y']+2)&255
    keep = game.cur
    for owner,count in game.bs.chain_ready:
        if count < 2 or owner not in game.active_ids():
            continue
        game.cur = owner
        p = game.players[owner]
        i = min(count-2,6)
        game.add_score(POINTS[i],p.x,p.y,popup=False)
        game.sfx(SOUNDS[i])
        cy,cx = p.ap.posted
        game.chain_scores[owner] = dict(age=2,x=(cx-16)&255,y=(cy+2)&255,index=i)
    game.bs.chain_ready.clear()
    game.cur = keep

def draw(game,surf):
    for owner,fx in game.chain_scores.items():
        for i,pic in enumerate(PICTURES[fx['index']]):
            surf.blit(game.gfx.sprite(0x1600+pic,7+owner),
                      ((fx['x']+16*i)&255,224-fx['y']))
