"""Single-player ending: native row dissolve and scrolling ROM text.

Main 1E64-1F8F, 563F-5775; B0:B34F, BEA9-BF36. The archived
bossend capture establishes 450 frames until the scroll, 1888 scroll frames,
then one frame for round selection and 144 frames for the zapped message/flash.
The Round 100 captive task carries into both ending paths (endingactors.py).
"""
from secretroom import display_blank

WIPE_START = 2
WIPE_FRAMES = 28*16
SCROLL_START = WIPE_START + WIPE_FRAMES
SCROLL_FRAMES = 59*32
SELECT_AT = SCROLL_START + SCROLL_FRAMES + 1
ZAP_WAIT = 60
ZAP_TOTAL = ZAP_WAIT + 84
SCRIPT = 0x150EA
WIPE_PICS = 0x13F38
ZAP_ROUNDS = 0x1F88
ZAP_TEXT = 0x1F74


def ending_rows(m, start, count, end):
    """5719: attribute, starting tile column, count, tile bytes; FF ends row."""
    out=[]; p=start
    for _ in range(count):
        row=[]
        while m[p]!=0xff:
            attr,x,n=m[p],m[p+1],m[p+2];p+=3
            row.append((attr,x,m[p:p+n]));p+=n
        p+=1;out.append(tuple(row))
    assert p==end
    return tuple(out)


def bad_rows(m):
    return ending_rows(m,SCRIPT,26,0x151BF)


def cooperative_rows(m, super_mode):
    return ending_rows(m,0x151BF,139,0x155AA) if super_mode else ending_rows(m,0x14D42,139,0x150EA)


def wipe_state(t):
    if not WIPE_START <= t < SCROLL_START:return None
    n=t-WIPE_START
    return 4+n//16,(n%16)//2


def scroll_pixels(t):
    return max(0,min(472,(t-SCROLL_START)//4))


def zap_round(m,index):
    return m[ZAP_ROUNDS+(index&7)]


class BadEnding:
    def __init__(self,g):
        self.g=g;self.t=0;self.target=None;self.done=False
        self.rows=bad_rows(g.rom.main)
        self.actors=[(p.pid,p.x,p.y,p.frame(),p.bank,p.facing>0) for p in g.each_player()]
        from endingactors import EndingActors
        self.rescue=getattr(getattr(g,"boss",None),"rescue",None) or EndingActors(g)
        self.bg=g.background.copy()
        # B0:B35C: award eligibility for the purple chest at a later round start.
        g.stat(0xF458)
        g.items.round_advanced()
        g.pending_sfx.clear()
        g.sfx(0)

    def step(self):
        self.t+=1
        g=self.g
        if self.t<SCROLL_START:self.rescue.step(True)
        if self.t==SCROLL_START:
            # B0:B389, confirmed by bossend sound queue at frame 1043.
            g.gfx.set_palette(g.rom.palette(0));g.sfx(0x2B)
        if self.t==SELECT_AT:
            # 1F30 uses the Z80 R register. Native RNG substitutes for R here;
            # the exact distribution table is unchanged, refresh phase isn't emulated.
            self.target=zap_round(g.rom.main,g.rng.randrange(8))
            g.sfx(0)
        if self.t==SELECT_AT+ZAP_TOTAL:
            self.done=True
            g.rank=g.rank_floor=0x1E
            g.ending=None;g.boss_end=None;g.boss=None
            g.hurry_music=False
            g.items.secs=g.items.secs_t=0
            g.load_level(self.target);g.state='play';g.sfx(0x30)

    def draw_hud(self,surf):
        g=self.g
        # Ending score objects overlay the scrolling playfield. The HUD font
        # uses pen 0 for its background (ordinary font uses pen 15).
        # Mask that background here, not in the ordinary round renderer.
        def text(chars,x,y,bank):
            for i,c in enumerate(chars):
                if c==' ':continue
                code=0x7b+int(c) if c.isdigit() else ord(c.lower())
                surf.blit(g.gfx.tile(code,bank,mask_zero=True),(x+i*8,y))
        def score(value,last):
            digits=str(value) if value>=10 else '00'
            text(digits,last-8*(len(digits)-1),8,0)
        text('1up',32,0,2);text('high score',88,0,1)
        score(g._ps()[0].score,56);score(g.high,144)
        if g._ps()[1].active:
            text('2up',200,0,5);score(g._ps()[1].score,224)

    def draw(self,surf):
        g=self.g;gfx=g.gfx;m=g.rom.main;t=self.t
        if self.target is not None:
            if display_blank(t-SELECT_AT-ZAP_WAIT):return
            self.draw_hud(surf)
            g.title.string(surf,ZAP_TEXT,0xD6E0,4) if getattr(g,'title',None) else self.zap_text(surf)
            return
        if t<SCROLL_START:
            self.draw_wipe(surf,t)
        else:
            self.draw_scroll(surf,scroll_pixels(t))
        self.draw_hud(surf)

    def draw_wipe(self,surf,t):
        g=self.g;gfx=g.gfx;m=g.rom.main
        surf.blit(self.bg,(0,0))
        ws=wipe_state(t)
        if ws:
            row,phase=ws
            # BEA9: clear each row after the seven successive dissolve tiles.
            if row>4:surf.fill((0,0,0),(0,16,256,(row-4)*8))
            a=WIPE_PICS+phase*2;code=m[a]+((m[a+1]&3)<<8);bank=(m[a+1]>>2)&15
            for col in range(32):
                if g.level.grid[row,col]==0:
                    surf.fill((0,0,0),(col*8,row*8-16,8,8))
                    if code:surf.blit(gfx.tile(code,bank),(col*8,row*8-16))
        self.draw_actors(surf,0)

    def draw_scroll(self,surf,d):
        gfx=self.g.gfx
        # 5701 clears the circular row, 5719 writes only the first 26 rows.
        # Each new row starts just off-screen and enters from the bottom.
        for r,row in enumerate(self.rows):
            if d < (r+1)*8 or d >= (r+33)*8:continue
            y=((8*r-d)&255)-16
            if y<=-8 or y>=224:continue
            for attr,x,chars in row:
                for i,c in enumerate(chars):
                    if c not in (0,0x20):surf.blit(gfx.tile(c+256*(attr&3),(attr>>2)&15),(8*(x+i),y))
        self.draw_actors(surf,d)

    def draw_actors(self,surf,dy):
        self.draw_rescue(surf,dy,self.g.gfx)

    def draw_rescue(self,surf,dy,gfx):
        for pid,x,y,code,bank,flip in self.actors:
            if not self.rescue.objects[pid].state&4 and y-dy>-16:
                surf.blit(gfx.sprite(code,bank,flip),(x,y-dy-16))
        self.rescue.draw(surf,gfx,dy)

    def zap_text(self,surf):
        from title import text_pos
        m=self.g.rom.main;x,y=text_pos(0xD6E0)
        for i,c in enumerate(m[ZAP_TEXT+1:ZAP_TEXT+1+m[ZAP_TEXT]]):
            if c!=0x20:surf.blit(self.g.gfx.tile(c,1),(x+i*8,y-16))


# Main 1EA1: 100 installments of BCD 1000 x10, one every five frames.
COOP_BONUS_FRAMES=500
COOP_PRE_SCROLL=COOP_BONUS_FRAMES+SCROLL_START+600+3
COOP_SCROLL_FRAMES=172*32
COOP_END=COOP_PRE_SCROLL+COOP_SCROLL_FRAMES  # credits end, not Normal game handoff
POST_FRAMES=0x960
POST_PICTURE=0x1B8BA
POST_PALETTE=0x1B9A4
POST_STRINGS=((0x1B7F0,0xD58A),(0x1B80E,0xD58E),(0x1B82C,0xD592),
              (0x1B84A,0xD5AA),(0x1B867,0xD5AE),(0x1B883,0xD5B2),(0x1B89F,0xD5B6))


class EndingBackdrop:
    """B0:B3AF and B732-B7F9: three original panels, palette cycling.

    The source starts this task at the final wipe row. Native timing uses
    the existing wipe/scroll boundaries; no cooperative capture yet.
    """
    def __init__(self,g):
        import numpy as np
        import pygame
        from intro import PANELS, BANK0, BACKDROP_BANK
        # B3AF writes exactly 26 rows starting at hardware Y=32.
        self.main=g.rom.main
        img=np.zeros((224,256),np.uint8)  # B3AF leaves the top two rows alone
        for table,x0,cols,base in PANELS:
            for row in range(26):
                for col in range(cols):
                    code=base+self.main[BANK0+table+row*cols+col]
                    x,y=x0+col*8,16+row*8
                    img[y:y+8,x:x+8]=BACKDROP_BANK*16+g.rom.tiles[code]
        self.surface=pygame.Surface((256,224),0,8)
        self.surface.set_palette([(0,0,0)]*256)
        pygame.surfarray.blit_array(self.surface,np.ascontiguousarray(img.T))
        self.pal=g.rom.palette(0).copy()
        self.pal[16*BACKDROP_BANK:16*(BACKDROP_BANK+1)]=0
        self.stage=self.tick=self.index=0

    def load(self,a,i):
        from intro import rgb, COLOUR_PENS
        for k,pen in enumerate(COLOUR_PENS):
            p=a+6*i+2*k
            self.pal[176+pen]=rgb(self.main[p],self.main[p+1])

    def step(self,rows):
        from intro import COLOUR_PENS
        self.tick+=1
        if self.stage==2:
            if self.tick==20:
                self.tick=0
                for pen in COLOUR_PENS:
                    # B7DE: when green is nonzero the store also clears red.
                    r,g,b=map(int,self.pal[176+pen])
                    if g:r=0;g=max(0,g-17)
                    elif r:r=max(0,r-17)
                    if b:b=max(0,b-17)
                    self.pal[176+pen]=(r,g,b)
            return
        if self.tick!=10:return
        self.tick=0;self.index+=1
        if self.stage==0:
            if self.index==10:
                self.stage=1;self.tick=9;self.index=0
            else:self.load(0x1383C,self.index)
        else:
            self.index%=10;self.load(0x13800,self.index)
            if rows>=162:
                self.stage=2;self.tick=self.index=0

    def draw(self,surf):
        self.surface.set_palette([tuple(map(int,c)) for c in self.pal])
        surf.blit(self.surface,(0,0))


class SecretGameHint:
    """B2:B77A-B7EF: Normal-only post-credits plaque and instructions.

    2C8 selects scenery object 19h, with graphics page 9; EC6 copies
    nine rows of 26 tiles, attribute 3Fh. E9A writes seven text lines.
    Main 1EE1 holds this static screen for 0960h frames.
    """
    def __init__(self,g):
        import pygame
        from attract import TextLayer,video_xy
        m=g.rom.main;gfx=g.gfx
        pal=gfx.pal.copy()
        for i in range(16):
            hi,lo=m[POST_PALETTE+2*i],m[POST_PALETTE+2*i+1]
            pal[240+i]=((hi>>4)*17,(hi&15)*17,(lo>>4)*17)
        gfx.set_palette(pal)
        self.bg=pygame.Surface((256,224));self.bg.fill((0,0,0))
        x,y=video_xy(0xCDD6)
        for row in range(9):
            for col in range(26):
                code=0x2700+m[POST_PICTURE+row*26+col]
                self.bg.blit(gfx.tile(code,15),(x+col*8,y+row*8-16))
        self.text=TextLayer(g.rom)
        for src,dest in POST_STRINGS:self.text.string(src,dest,0)

    def draw(self,surf,gfx):
        surf.blit(self.bg,(0,0));self.text.draw(surf,gfx)


# 6B9F/6BC2 and B0:B884: the three fixed celebration tile rectangles.
# The ending text objects select graphics page 10 during this part of the scene.
CELEBRATION_PANELS=((0x13893,0xD818,8,8,0x26),
                    (0x6C5F,0xD560,4,10,0x1C),
                    (0x6C5F,0xDA20,4,10,0x1C),
                    (0x6C87,0xD690,2,20,0x1C))

class HappyArtwork:
    """Original final poses and tile art, isolated from the gameplay palette.

    The film establishes that the signs/heart are visible during the wipe and
    then scroll away with the text. Full preceding rescue choreography still
    needs translation; the final couple and heart coordinates are from 6B80,
    6B0D and 6B47. The native handoff at the start of the wipe is a measured
    approximate phase boundary, not an asserted frame-exact capture match.
    """
    def __init__(self,g,owner):
        from gfx import Gfx
        from title import text_pos
        from enemygfx import picture
        self.m=g.rom.main;self.gfx=Gfx(g.rom);self.pal=g.gfx.pal.copy()
        # B0:B878 copies palette bank 7 to bank 9 for the hearts.
        self.pal[9*16:10*16]=self.pal[7*16:8*16]
        self.phase=None;self.cells=[]
        for a,dest,rows,cols,attr in CELEBRATION_PANELS:
            if a==0x6C87 and owner:attr=0x20
            x,y=text_pos(dest)
            for row in range(rows):
                for col in range(cols):
                    self.cells.append((x+8*col,y-16+8*row,picture(self.m[a+row*cols+col],attr,10)))

    def colour(self,t):
        # B0:B8D3: two-frame timer, six entries, pen F93A (bank 9 pen 13).
        phase=(t//2)%6 if t>=2 else -1
        if phase!=self.phase:
            from intro import rgb
            if phase>=0:
                a=0x138F1+2*phase
                self.pal[9*16+13]=rgb(self.m[a],self.m[a+1])
            else:self.pal[9*16+13]=self.pal[7*16+13]
            self.gfx.set_palette(self.pal.copy());self.phase=phase

    def draw_panels(self,surf,t,dy=0):
        self.colour(t)
        for x,y,pic in self.cells:
            if -8<y-dy<224:surf.blit(self.gfx.tile(*pic),(x,y-dy))



class CooperativeEnding(BadEnding):
    """First cooperative presentation pass, using the original text/score routines.

    The shared 67B3 captive/character task runs during the celebration.
    The Normal-only post-credit plaque uses B2:B77A tables.
    The real ending branches share this renderer, not the former Round 60 loop.
    """
    def __init__(self,g,owner):
        super().__init__(g)
        self.rows=cooperative_rows(g.rom.main,g.super_mode)
        self.owner=owner
        self.super_mode=g.super_mode
        self.awards=0
        self.post=None
        self.backdrop=None
        self.artwork=HappyArtwork(g,owner)
        self.end_at=COOP_END+(0 if self.super_mode else POST_FRAMES)

    def step(self):
        self.t+=1
        g=self.g
        if self.t<COOP_PRE_SCROLL:self.rescue.step(True)
        if self.t<=COOP_BONUS_FRAMES and self.t%5==0:
            keep=g.cur;g.cur=self.owner
            g.add_score(10000,0,0,popup=False)
            g.cur=keep;self.awards+=1
        if self.t==COOP_BONUS_FRAMES:
            # 6AE3: the hearts are installed and sound 1Ch is requested.
            g.sfx(0x1C)
        if self.t==COOP_BONUS_FRAMES+SCROLL_START:
            self.backdrop=EndingBackdrop(g)
        if self.backdrop is not None and self.t<COOP_END:
            self.backdrop.step(max(0,(self.t-COOP_PRE_SCROLL)//32))
        if self.t==COOP_PRE_SCROLL:
            g.gfx.set_palette(g.rom.palette(0))
            # 1Ch is an indefinite OPN layer-B pattern, not a one-shot.
            # 04h parks the three original OPN-B silence tracks (33FDh).
            # Stop the celebration at the music/scroll boundary, then start
            # the original OPL-A ending tune; no global FM reset is needed.
            g.sfx(0x04,0x14)
        if self.t==COOP_END and not self.super_mode:
            self.post=SecretGameHint(g)
        if self.t==self.end_at:
            self.done=True
            g.ending=None;g.boss_end=None;g.boss=None
            g.sfx(2);g.later(5,8)
            # Existing single-entry name screen is retained until the independent
            # P1/P2 high-score task is implemented. Both records are retained.
            g.cur=max(g.active_ids(),key=lambda i:g._ps()[i].score)
            g.finish_game(completed=True)

    def draw_actors(self,surf,dy):
        self.artwork.colour(self.t-COOP_BONUS_FRAMES)
        self.draw_rescue(surf,dy,self.artwork.gfx)

    def draw(self,surf):
        t=self.t
        if self.post is not None:
            self.post.draw(surf,self.g.gfx)
        elif t<=COOP_BONUS_FRAMES:
            surf.blit(self.bg,(0,0));self.draw_actors(surf,0)
        elif t<COOP_BONUS_FRAMES+SCROLL_START:
            self.draw_wipe(surf,t-COOP_BONUS_FRAMES)
        elif t<COOP_PRE_SCROLL:
            if self.backdrop:self.backdrop.draw(surf)
            self.draw_actors(surf,0)
        else:
            if self.backdrop:self.backdrop.draw(surf)
            self.draw_scroll(surf,min(172*8,(t-COOP_PRE_SCROLL)//4))
        if self.post is None and t>=COOP_BONUS_FRAMES:
            dy=max(0,(t-COOP_PRE_SCROLL)//4)
            self.artwork.draw_panels(surf,t-COOP_BONUS_FRAMES,dy)
        self.draw_hud(surf)
