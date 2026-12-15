"""Bubble Bobble: native game using locally prepared runtime data."""
import argparse
import os
import sys

import pygame

from assets import Assets, AssetError
from gfx import Gfx
from game import Game, Input, W, H
from audio import Audio
from screenshots import save_screenshot
from scorestore import ScoreStore, DEFAULT_PATH, diagnostic_run
from cabinet import SettingsStore, Menu, DEFAULT_PATH as SETTINGS_PATH
from bezel import Bezel

# MAME's default keys: player 1 arrows + Left Ctrl / Left Alt (Z / X and Space also work),
# player 2 D / G + A / S, coins 5 / 6, starts 1 / 2
FIRE_KEYS = (pygame.K_z, pygame.K_SPACE, pygame.K_LCTRL, pygame.K_RCTRL)
JUMP_KEYS = (pygame.K_x, pygame.K_UP, pygame.K_LALT)
P2_FIRE_KEYS = (pygame.K_a,)
P2_JUMP_KEYS = (pygame.K_s, pygame.K_r)


def main():
    ap = argparse.ArgumentParser(description="Bubble Bobble (native Python)")
    ap.add_argument("--assets", help="path to prepared game_data.npz")
    ap.add_argument("--settings", default=str(SETTINGS_PATH), help="cabinet settings JSON path")
    ap.add_argument("--scores", default=str(DEFAULT_PATH), help="high-score JSON path (default beside main.py)")
    ap.add_argument("--no-save-scores", action="store_true", help="use factory scores and disable disk persistence")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--frames", type=int, default=0, help="exit after this many rendered frames; 0 = unlimited")
    ap.add_argument("--round", type=int, default=1, help="start round (1-100)")
    ap.add_argument("--scale", type=int, default=3)
    ap.add_argument("--bezel", action="store_true", help="start with optional cabinet artwork (F10 toggles)")
    ap.add_argument("--super", action="store_true", help="enable the original hidden Super Bubble Bobble mode")
    ap.add_argument("--invincible", action="store_true", help="diagnostic: prevent player deaths and elemental stuns (both players; no change to boss health)")
    ap.add_argument("--trace-boss", action="store_true", help="print boss hit, trap, contact, escape and departure events with coordinates")
    ap.add_argument("--infinite", action="store_true", help="unlimited lives for both players; normal deaths and respawns")
    ap.add_argument("--test-highscores", action="store_true", help="diagnostic: preview both player name-entry screens (requires --nointro)")
    ap.add_argument("--test-ending", nargs="?", const="bad", choices=("bad", "happy", "true"), help="diagnostic: preview a Round 100 ending (requires --round 100 --nointro; bare flag = bad)")
    ap.add_argument("--test-fireball", action="store_true", help="make the next eligible ambient bubble a rare fireball bubble (requires --nointro)")
    ap.add_argument("--test-extend", action="store_true", help="trigger player 1 EXTEND once play begins (requires --nointro)")
    ap.add_argument("--test-item", type=int, choices=range(54), metavar="0-53", help="force one special item effect after 120 gameplay frames (requires --nointro)")
    ap.add_argument("--list-rounds", action="store_true", help="show first appearances of all enemy species and exit")
    ap.add_argument("--tutorial", action="store_true", help="jump directly to the single-player instructional attract demo")
    ap.add_argument("--demo", type=int, choices=range(1,8), metavar="1-7", help="jump directly to an attract gameplay recording")
    ap.add_argument("--mute", action="store_true", help="no sound")
    ap.add_argument("--nointro", action="store_true", help="skip the title screen and intro")
    args = ap.parse_args()
    if (args.test_item is not None or args.test_extend or args.test_fireball) and not args.nointro:
        ap.error("--test-item, --test-extend and --test-fireball require --nointro")

    if args.test_highscores and (not args.nointro or args.test_ending or args.demo or args.tutorial):
        ap.error("--test-highscores requires --nointro without an ending or demo")

    if args.test_ending and (not args.nointro or args.round != 100 or args.demo or args.tutorial):
        ap.error("--test-ending requires --round 100 --nointro without an attract demo")

    if args.test_ending in ("happy", "true"):
        args.super = args.test_ending == "true"

    try:
        rom = Assets(args.assets)
    except AssetError as e:
        sys.exit(f"Asset problem: {e}")

    if args.test_fireball and rom.level_desc(max(0, args.round - 1) % 100)[3] == 0xAA:
        ap.error("This round has no ambient bubble vents; use --round 3 with --test-fireball")

    if args.list_rounds:
        from roundguide import print_guide
        print_guide(rom, super_mode=args.super)
        return

    pygame.mixer.pre_init(44100, -16, 2, 512)
    pygame.init()
    pygame.display.set_caption("Bubble Bobble")
    bezel = Bezel()
    bezel_on = False
    fullscreen = False

    def make_window():
        if fullscreen:
            return pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        h = H * args.scale
        w = round(h * 16 / 9) if bezel_on else W * args.scale
        return pygame.display.set_mode((w, h))

    window = make_window()
    if args.bezel and bezel.load():
        bezel_on = True
        window = make_window()
    screen = pygame.Surface((W, H))
    clock = pygame.time.Clock()
    gfx = Gfx(rom)
    sound = None
    if not args.mute and rom.sound:
        sound = Audio(rom.sound)
        if not sound.ok:
            sound = None
    intro = args.round == 1 and not args.nointro
    score_store = None if args.no_save_scores or diagnostic_run(args) else ScoreStore(args.scores)
    settings_store = SettingsStore(args.settings)
    settings = settings_store.load()
    def new_game():
        game = Game(rom, gfx, start_level=max(0, args.round - 1), seed=args.seed, sound=sound, intro=intro, infinite=args.infinite, super_mode=args.super, invincible=args.invincible, score_store=score_store, settings=settings)
        game.trace_boss = args.trace_boss
        if not intro and args.round > 1 and not args.demo and not args.tutorial and not args.test_ending:
            game.direct_entry()
        if args.demo is not None:
            if game.state != "title":
                game.go_title()
            game.demo_index = args.demo - 1
            game.attract.go("demo")
        if args.tutorial:
            if game.state != "title":
                game.go_title()
            game.attract.go("tutorial")
        if args.test_ending == "bad":
            game.begin_bad_ending()
        elif args.test_ending in ("happy", "true"):
            game.super_mode = args.test_ending == "true"
            game.join(1)
            game.begin_cooperative_ending()
        if args.test_highscores:
            game.join(1)
            game._ps()[0].score = 200000
            game._ps()[1].score = 250000
            game.start_over()
        return game
    game = new_game()
    test_item_pending = args.test_item
    test_extend_pending = args.test_extend
    test_fireball_pending = args.test_fireball
    menu = None
    inp = Input()
    inp2 = Input()
    paused = False
    pygame.mouse.set_visible(False)

    rendered = 0
    while True:
        inp.jump_pressed = inp.fire_pressed = inp.start_pressed = inp.coin_pressed = False
        inp2.jump_pressed = inp2.fire_pressed = inp2.start2_pressed = False
        capture_requested = False
        skip_step = False
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                return
            if ev.type == pygame.KEYDOWN:
                if menu is not None:
                    if ev.key in (pygame.K_ESCAPE, pygame.K_F2):
                        menu = None
                        if sound: sound.set_paused(paused)
                        skip_step = True
                    elif ev.key == pygame.K_F10:
                        if bezel_on or bezel.load():
                            bezel_on = not bezel_on
                            if not fullscreen:
                                window = make_window()
                    elif ev.key == pygame.K_F11:
                        fullscreen = not fullscreen
                        window = make_window()
                    elif ev.key == pygame.K_F12:
                        capture_requested = True
                    elif ev.key == pygame.K_UP:
                        menu.move(-1)
                    elif ev.key == pygame.K_DOWN:
                        menu.move(1)
                    elif ev.key == pygame.K_LEFT:
                        menu.change(-1)
                    elif ev.key == pygame.K_RIGHT:
                        menu.change(1)
                    elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                        updated = menu.accept()
                        if updated is not None:
                            changed = updated != settings
                            settings = updated
                            menu = None
                            if changed:
                                if sound: sound.command(0)
                                game = new_game()
                                paused = False
                                test_item_pending = args.test_item
                                test_extend_pending = args.test_extend
                                test_fireball_pending = args.test_fireball
                            if sound: sound.set_paused(paused)
                            skip_step = True
                    continue
                if ev.key == pygame.K_F2:
                    menu = Menu(settings, settings_store)
                    if sound: sound.set_paused(True)
                    continue
                if ev.key == pygame.K_F3:
                    if sound: sound.command(0)
                    game = new_game()
                    paused = False
                    if sound: sound.set_paused(False)
                    test_item_pending = args.test_item
                    test_extend_pending = args.test_extend
                    test_fireball_pending = args.test_fireball
                    skip_step = True
                    continue
                if ev.key == pygame.K_ESCAPE:
                    return
                if ev.key in (pygame.K_p, pygame.K_F5):
                    paused = not paused
                    if sound:
                        sound.set_paused(paused)
                if ev.key == pygame.K_m and sound:
                    sound.volume = 0.0 if sound.volume else 0.8
                if ev.key == pygame.K_F12:
                    capture_requested = True
                if ev.key == pygame.K_F10:
                    if bezel_on or bezel.load():
                        bezel_on = not bezel_on
                        if not fullscreen:
                            window = make_window()
                if ev.key == pygame.K_F11:
                    fullscreen = not fullscreen
                    window = make_window()
                if ev.key in FIRE_KEYS:
                    inp.fire_pressed = True
                if ev.key in JUMP_KEYS:
                    inp.jump_pressed = True
                if ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_1):
                    inp.start_pressed = True
                if ev.key == pygame.K_2:
                    inp2.start2_pressed = True
                if ev.key in (pygame.K_5, pygame.K_6, pygame.K_c):
                    inp.coin_pressed = True
                if ev.key in P2_FIRE_KEYS:
                    inp2.fire_pressed = True
                if ev.key in P2_JUMP_KEYS:
                    inp2.jump_pressed = True
        keys = pygame.key.get_pressed()
        inp.left = keys[pygame.K_LEFT]
        inp.right = keys[pygame.K_RIGHT]
        inp.jump = any(keys[k] for k in JUMP_KEYS)
        inp.fire = any(keys[k] for k in FIRE_KEYS)
        inp2.left = keys[pygame.K_d]
        inp2.right = keys[pygame.K_g]
        inp2.jump = any(keys[k] for k in P2_JUMP_KEYS)
        inp2.fire = any(keys[k] for k in P2_FIRE_KEYS)

        if not paused and menu is None and not skip_step:
            game.step(inp, inp2)
            if test_fireball_pending and game.state == "play" and not game.scroll and game.direct_help_t is None and not game.ready:
                game.bs.force_rare = True
                test_fireball_pending = False
            if test_extend_pending and game.frame >= 120 and game.state == "play" and not game.scroll and game.direct_help_t is None and not game.ready:
                keep = game.cur
                game.cur = 0
                for n in range(6): game.collect_letter(n)
                game.cur = keep
                test_extend_pending = False
            if test_item_pending is not None and game.frame >= 120 and game.state == "play" and not game.scroll and game.direct_help_t is None:
                game.item_effect(test_item_pending)
                test_item_pending = None
        if menu is not None:
            menu.draw(window)
        else:
            game.draw(screen)
            if paused:
                gfx.text(screen, "PAUSE", 108, 140, 4)
            bezel.draw(window, screen, bezel_on)
        if capture_requested:
            try:
                print(f"Screenshot saved: {save_screenshot(window if menu is not None else screen)}", flush=True)
            except (OSError, pygame.error) as exc:
                print(f"Screenshot failed: {exc}", file=sys.stderr, flush=True)
        pygame.display.flip()
        clock.tick(60)
        rendered += 1
        if args.frames and rendered >= args.frames:
            return


if __name__ == "__main__":
    main()
