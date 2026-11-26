"""Complexion's own overlays: painted, compressed and registered with LooksMenu (C-5, C-7).

    python tools/paint/make_marks.py [--data <game Data>] [--only <id prefix>]

Writes, all generated (never edit by hand):
- data/Textures/Overlays/Complexion/<id>_d.dds   BC3 with mipmaps (texconv)
- data/Materials/Overlays/Complexion/<id>.bgem   an effect material
- data/F4SE/Plugins/F4EE/Overlays/Complexion.esp/overlays.json   LooksMenu's templates (the folder named after
  the plugin, as LooksMenu loads them -- the scar Rapport's sweat carried for three releases)
- data/tags/complexion.json   their tags, for the composer
and build/marks_preview_<sex>.png, every template front and back.

The material is byte for byte a BGEM the game already draws (INVB's M_Back_Abraxo: alpha blending SRC_ALPHA /
INV_SRC_ALPHA, version 2, a 63-byte header), with the diffuse and the body normal swapped in -- not a header
re-derived from a format description (Rapport's make_overlays.py notes why: one byte off shifts every field).
"""
import argparse
import json
import pathlib
import shutil
import struct
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import decals  # noqa: E402
import flash  # noqa: E402
import hair  # noqa: E402
import hands  # noqa: E402
import life  # noqa: E402
import marks  # noqa: E402
import real  # noqa: E402
import realism  # noqa: E402
import seams  # noqa: E402
import skin  # noqa: E402
import synth55413  # noqa: E402
import synthskin  # noqa: E402
import traits  # noqa: E402
HAIR_RGB = realism.HAIR  # skin adds ginger, lightbrown, darkbrown
from body import UVMap  # noqa: E402
from preview import sheet  # noqa: E402

ROOT = HERE.parent.parent
DATA = pathlib.Path(r'D:\SteamFreeGames\Fallout 4 AE\Data')
TEXCONV = [pathlib.Path(r'D:\xEdit.4.1.5f\Edit Scripts\Texconvx64.exe'), pathlib.Path(r'D:\DynDOLOD\Edit Scripts\Texconvx64.exe')]
NORMAL = {'female': 'actors/character/basehumanfemale/FemaleBody_n.dds',
          'male': 'actors/character/basehumanmale/BaseMaleBody_n.dds'}
# The material MULTIPLIES the skin, as porcOverlays' moles and scars do (their BGEMs, read 2026-10-03): blend
# source DEST_COLOR (4), destination ZERO (1), so the frame becomes skin x texture x base colour x scale. A texel
# at NEUTRAL leaves the skin alone, darker darkens it, lighter lightens it -- and it is lit and shadowed with the
# skin, on any skin tone. Measured in game the same day: INVB's alpha blending (SRC_ALPHA / INV_SRC_ALPHA) draws
# unlit, so pale scars glowed in a dark corner; with "effect lighting" switched on the marks did not show at all.
# Header: porc's Moles_01.BGEM (blend 1/4/1, alpha test, z write, z test, SSR); base colour 1,1,1, scale 2.
SCALE = 2.0
NEUTRAL = 1.0 / SCALE
BGEM_HEAD = bytes.fromhex(
    '4247454d020000000300000000000000000000000000803f0000803f0000803f01040000000100000000010101010000000000000000'
    '000000000000803f00')
BGEM_MID = bytes.fromhex('01000000000100000000')
# Textures are BC7: BC1's 5-6-5 colours cannot hold the neutral grey. 0.1.0 stored it as (132, 130, 132)/255 and
# brightened the whole body ~3.5% per overlay; 0.1.1's base colour fixed the clean skin, but the faint soft edge of
# every mark (1-4 levels off neutral) still decoded to 126/129, a 2-5% patch around each mole, pimple and hair (a
# player's report, 2026-10-04). BC7 holds 128 exactly (patch error 0.1-0.3%, measured); 128 x 2 x 255/256 = 1.
BASE_COLOUR = (255 / 256, 255 / 256, 255 / 256)
BGEM_TAIL = bytes.fromhex(
    '0100000000' '000000000000' + struct.pack('<fff', *BASE_COLOUR).hex() + struct.pack('<f', SCALE).hex() +
    '00000000000000000000000000000000' '00000000' '00' '00000000')
assert len(BGEM_HEAD) == 63 and len(BGEM_TAIL) == 52

# id, sex, painter, args, texture size, tags
MARKS = []


def add(prefix, sexes, painter, args, size, tags, count):
    for sex in sexes:
        for k in range(count):
            MARKS.append((f'Complexion_{prefix}_{"F" if sex == "female" else "M"}{k + 1:02d}', sex, painter, args, size, tags))


ROUGH = dict(style=[], emblem=None, lore='fits', adult=False, quality='ok')
add('BruiseFresh', ('female', 'male'), 'bruises', ((2, 4), 'fresh'), 2048, dict(ROUGH, kind='bruise', regions=[], size='small', note='fresh bruises'), 3)
add('BruiseOld', ('female', 'male'), 'bruises', ((2, 4), 'old'), 2048, dict(ROUGH, kind='bruise', regions=[], size='small', note='fading yellow bruises'), 2)
add('GrimeLight', ('female', 'male'), 'grime', (0.35,), 2048, dict(ROUGH, kind='dirt', regions=[], size='medium', note='light ground-in dirt'), 2)
add('GrimeHeavy', ('female', 'male'), 'grime', (0.85,), 2048, dict(ROUGH, kind='dirt', regions=[], size='medium', note='heavy grime'), 2)
add('Blood', ('female', 'male'), 'dried_blood', (), 2048, dict(ROUGH, kind='blood', regions=[], size='medium', note='dried blood, drips, spatter'), 3)
add('LashesFresh', ('female', 'male'), 'lashes', ((4, 8), False), 2048, dict(ROUGH, kind='marks', regions=['back'], size='large', note='fresh whip welts'), 2)
add('LashesHealed', ('female', 'male'), 'lashes', ((4, 8), True), 2048, dict(ROUGH, kind='scar', regions=['back'], size='large', note='healed whip scars'), 1)
add('Spank', ('female', 'male'), 'spank', (), 2048, dict(ROUGH, kind='marks', regions=['butt'], size='medium', note='reddened buttocks, handprints'), 2)
add('Moles', ('male',), 'moles', ((15, 40),), 2048, dict(ROUGH, kind='mole', regions=[], size='tiny', note='moles'), 3)
add('Scar', ('male',), 'scars', ((2, 4), False), 2048, dict(ROUGH, kind='scar', regions=[], size='small', note='healed scars'), 2)
add('ScarStitched', ('male',), 'scars', ((1, 2), True), 2048, dict(ROUGH, kind='scar', regions=[], size='small', note='stitched scars'), 2)
add('PubicFull', ('male',), 'pubic_hair', ('full', 2048), 2048, dict(ROUGH, kind='pubic_hair', regions=['pubic'], size='large', note='full pubic hair'), 2)
add('PubicTrim', ('male',), 'pubic_hair', ('trim', 2048), 2048, dict(ROUGH, kind='pubic_hair', regions=['pubic'], size='small', note='trimmed pubic hair'), 1)
add('PubicTrail', ('male',), 'pubic_hair', ('trail', 2048), 2048, dict(ROUGH, kind='pubic_hair', regions=['pubic'], size='medium', note='pubic hair and a trail'), 1)
# 2026-10-03: more men's variety -- every man in Diamond City shared 4 pubic and 3 mole sheets. Appended last,
# so the seeds of everything above (their place in this list) stay as they were.
BROWN, GREY = (0.16, 0.10, 0.06), (0.42, 0.40, 0.38)
add('PubicFullBrown', ('male',), 'pubic_hair', ('full', 2048, BROWN), 2048, dict(ROUGH, kind='pubic_hair', regions=['pubic'], size='large', note='full pubic hair, brown'), 2)
add('PubicFullGrey', ('male',), 'pubic_hair', ('full', 2048, GREY), 2048, dict(ROUGH, kind='pubic_hair', regions=['pubic'], size='large', note='full pubic hair, greying'), 1)
add('PubicTrimBrown', ('male',), 'pubic_hair', ('trim', 2048, BROWN), 2048, dict(ROUGH, kind='pubic_hair', regions=['pubic'], size='small', note='trimmed pubic hair, brown'), 2)
add('PubicTrailBrown', ('male',), 'pubic_hair', ('trail', 2048, BROWN), 2048, dict(ROUGH, kind='pubic_hair', regions=['pubic'], size='medium', note='pubic hair and a trail, brown'), 1)
add('MolesMore', ('male',), 'moles', ((10, 30),), 2048, dict(ROUGH, kind='mole', regions=[], size='tiny', note='moles'), 3)

# ---- C-13 (2026-10-03): the realism layer
BOTH, F, M = ('female', 'male'), ('female',), ('male',)
add('Freckles', F, 'freckles', (0.7,), 2048, dict(ROUGH, kind='freckles', regions=[], size='medium', note='sun freckles'), 3)
add('Freckles', M, 'freckles', (0.6,), 2048, dict(ROUGH, kind='freckles', regions=[], size='medium', note='sun freckles'), 2)
add('Birthmark', BOTH, 'birthmark', (), 2048, dict(ROUGH, kind='birthmark', regions=[], size='small', note='a birthmark'), 2)
add('Pores', BOTH, 'pores', (0.7,), 2048, dict(ROUGH, kind='skin', regions=[], size='full', note='skin texture'), 2)
add('Veins', F, 'veins', (), 2048, dict(ROUGH, kind='skin', regions=[], size='small', note='faint veins'), 2)
add('Veins', M, 'veins', (), 2048, dict(ROUGH, kind='skin', regions=[], size='small', note='faint veins'), 1)
add('Stretch', F, 'stretch_marks', (), 2048, dict(ROUGH, kind='skin', regions=[], size='small', note='stretch marks'), 3)
add('Stretch', M, 'stretch_marks', (), 2048, dict(ROUGH, kind='skin', regions=[], size='small', note='stretch marks'), 1)
add('Pimples', BOTH, 'pimples', (0.5,), 2048, dict(ROUGH, kind='acne', regions=[], size='small', note='pimples'), 2)
for tone in ('pink', 'brown', 'dark'):
    add(f'Nipples{tone.title()}', F, 'nipples', (tone, True), 2048, dict(ROUGH, kind='nipple', regions=['breasts'], size='small', note=f'{tone} areolas'), 1)
    add(f'Nipples{tone.title()}', M, 'nipples', (tone, False), 2048, dict(ROUGH, kind='nipple', regions=['chest'], size='tiny', note=f'{tone} nipples'), 1)
for style, colours, size in (('natural', ('brown', 'black', 'auburn', 'blond'), 'large'), ('trimmed', ('brown', 'black', 'blond'), 'small'),
                             ('triangle', ('brown', 'black'), 'medium'), ('landing', ('brown', 'black'), 'small')):
    for colour in colours:
        add(f'Pubic{style.title()}{colour.title()}', F, 'pubic_female', (style, colour), 2048,
            dict(ROUGH, kind='pubic_hair', regions=['pubic'], size=size, note=f'{style} pubic hair, {colour}'), 1)
add('Stubble', F, 'stubble_female', ('brown',), 2048, dict(ROUGH, kind='body_hair', regions=[], size='small', note='leg and underarm stubble'), 2)
for colour in ('brown', 'black', 'grey'):
    add(f'ChestHair{colour.title()}', M, 'body_hair_male', ('chest', colour), 2048, dict(ROUGH, kind='body_hair', regions=['chest'], size='medium', note=f'chest hair, {colour}'), 1)
for colour in ('brown', 'black'):
    add(f'LimbHair{colour.title()}', M, 'body_hair_male', ('limbs', colour), 2048, dict(ROUGH, kind='body_hair', regions=[], size='medium', note=f'arm and leg hair, {colour}'), 1)

# ---- C-13: drawn tattoos -- (name, design, spot, side, width, ink, crude, size, style, emblem, adult, note)
SPOT_REGION = {'chest': 'chest', 'belly': 'belly', 'upper_back': 'back', 'lower_back': 'lower_back', 'waist_back': 'lower_back', 'neck_back': 'neck',
               'shoulder': 'shoulders', 'thigh': None, 'thigh_back': None, 'calf': None, 'hip': 'pelvis', 'butt': 'butt'}
TATTOOS = [
    ('NoMercy', ('word', 'No Mercy', 'blackletter', 0.0), 'chest', 0, 12, 'fresh', 0.0, 'medium', ['script', 'crude'], 'raiders', False, '"No Mercy" across the chest'),
    ('Rust', ('word', 'RUST', 'stencil', 0.0), 'forearm', 1, 6, 'faded', 0.8, 'small', ['script', 'crude'], None, False, '"RUST" on the forearm'),
    ('Kill', ('word', 'KILL', 'pirate', 0.0), 'forearm', -1, 6, 'fresh', 0.5, 'small', ['script', 'crude'], None, False, '"KILL" on the forearm'),
    ('Wasteland', ('word', 'Wasteland', 'blackletter', 0.06), 'upper_back', 0, 16, 'fresh', 0.0, 'large', ['script'], None, False, '"Wasteland" across the back'),
    ('RaiderWord', ('word', 'Raider', 'pirate', 0.0), 'lower_back', 0, 12, 'fresh', 0.3, 'medium', ['script', 'crude'], 'raiders', False, '"Raider" on the lower back'),
    ('Love', ('word', 'LOVE', 'stencil', 0.0), 'forearm', -1, 6, 'faded', 0.9, 'small', ['script', 'crude'], None, False, 'prison "LOVE"'),
    ('Hate', ('word', 'HATE', 'stencil', 0.0), 'forearm', 1, 6, 'faded', 0.9, 'small', ['script', 'crude'], None, False, 'prison "HATE"'),
    ('Mom', ('word', 'Mom', 'western', 0.0), 'upper_arm', 1, 5, 'faded', 0.4, 'small', ['script'], None, False, '"Mom" on the upper arm'),
    ('Thirteen', ('word', '13', 'pirate', 0.0), 'neck_back', 0, 3, 'faded', 0.7, 'tiny', ['script', 'crude'], None, False, '"13" on the neck'),
    ('Hope', ('word', 'Hope', 'script', 0.0), 'hip', 1, 6, 'fresh', 0.0, 'small', ['script', 'floral'], None, False, '"Hope" on the hip'),
    ('Faith', ('word', 'Faith', 'script', 0.0), 'lower_back', 0, 10, 'fresh', 0.0, 'small', ['script', 'floral'], None, False, '"Faith" on the lower back'),
    ('Forever', ('word', 'Forever', 'script', 0.0), 'thigh', -1, 8, 'fresh', 0.0, 'small', ['script', 'floral'], None, False, '"Forever" on the thigh'),
    ('Steel', ('word', 'STEEL', 'stencil', 0.0), 'upper_arm', 1, 7, 'fresh', 0.0, 'small', ['script', 'military'], 'bos', False, '"STEEL" on the upper arm'),
    ('AtomPraised', ('word', 'Atom Be Praised', 'blackletter', 0.08), 'upper_back', 0, 16, 'faded', 0.2, 'large', ['script', 'religious'], 'atom', False, '"Atom Be Praised" across the back'),
    ('MinutemenWord', ('word', 'Minutemen', 'western', 0.0), 'upper_arm', -1, 8, 'fresh', 0.0, 'small', ['script', 'military'], 'minutemen', False, '"Minutemen" on the upper arm'),
    ('Property', ('word', 'PROPERTY', 'stencil', 0.0), 'lower_back', 0, 12, 'fresh', 0.4, 'medium', ['script', 'degrading', 'crude'], None, True, '"PROPERTY" on the lower back'),
    ('Sold', ('word', 'SOLD', 'stencil', 0.0), 'butt', 1, 6, 'red', 0.3, 'small', ['script', 'degrading', 'crude'], None, True, '"SOLD" on a buttock'),
    ('Owned', ('word', 'OWNED', 'pirate', 0.0), 'thigh_back', -1, 7, 'fresh', 0.3, 'small', ['script', 'degrading', 'crude'], None, True, '"OWNED" on the back of the thigh'),
    ('MandalaBack', ('mandala',), 'upper_back', 0, 12, 'fresh', 0.0, 'large', ['geometric'], None, False, 'a mandala between the shoulders'),
    ('MandalaThigh', ('mandala',), 'thigh', 1, 8, 'fresh', 0.0, 'medium', ['geometric', 'floral'], None, False, 'a mandala on the thigh'),
    ('TribalLowerBack', ('tribal',), 'waist_back', 0, 16, 'fresh', 0.0, 'medium', ['tribal'], None, False, 'a tribal piece on the lower back'),
    ('TribalShoulder', ('tribal',), 'shoulder', -1, 10, 'fresh', 0.0, 'medium', ['tribal'], None, False, 'a tribal piece on the shoulder'),
    ('TribalChest', ('tribal',), 'chest', 0, 14, 'fresh', 0.0, 'medium', ['tribal'], None, False, 'a tribal piece across the chest'),
    ('BarcodeNeck', ('barcode',), 'neck_back', 0, 5, 'fresh', 0.0, 'tiny', ['geometric'], None, False, 'a barcode on the neck'),
    ('BarcodeArm', ('barcode',), 'forearm', 1, 5, 'fresh', 0.0, 'small', ['geometric'], None, False, 'a barcode on the forearm'),
    ('PrisonDots', ('dots',), 'forearm', -1, 2.4, 'faded', 0.5, 'tiny', ['crude'], None, False, 'five prison dots'),
    ('AtomShoulder', ('emblem', 'atom'), 'shoulder', 1, 6, 'fresh', 0.0, 'small', ['emblem', 'religious'], 'atom', False, 'the Atom on the shoulder'),
    ('AtomChest', ('emblem', 'atom'), 'chest', 0, 9, 'faded', 0.2, 'medium', ['emblem', 'religious'], 'atom', False, 'the Atom on the chest'),
    ('VaultTecArm', ('emblem', 'vault_tec'), 'forearm', -1, 5, 'fresh', 0.0, 'small', ['emblem'], 'vault_tec', False, 'the Vault-Tec gear on the forearm'),
    ('VaultTecUpperArm', ('emblem', 'vault_tec'), 'upper_arm', 1, 6, 'faded', 0.0, 'small', ['emblem'], 'vault_tec', False, 'the Vault-Tec gear on the upper arm'),
    # Not the Brotherhood's sign (alasdairn, 10-09: "nothing like a Brotherhood of Steel symbol"): a winged sword in a
    # ring, no faction emblem; the ids stay, so saved looks keep them.
    ('BoSBack', ('emblem', 'bos'), 'upper_back', 0, 12, 'fresh', 0.0, 'large', ['military', 'geometric'], None, False, 'a winged sword in a ring on the back'),
    ('BoSArm', ('emblem', 'bos'), 'upper_arm', -1, 6, 'fresh', 0.0, 'small', ['military', 'geometric'], None, False, 'a winged sword in a ring on the upper arm'),
    ('MinutemenShoulder', ('emblem', 'minutemen'), 'shoulder', 1, 6, 'fresh', 0.0, 'small', ['emblem', 'military'], 'minutemen', False, 'the Minutemen star on the shoulder'),
    ('MinutemenChest', ('emblem', 'minutemen'), 'chest', -1, 6, 'faded', 0.0, 'small', ['emblem', 'military'], 'minutemen', False, 'the Minutemen star on the chest'),
    ('RailroadWrist', ('emblem', 'railroad'), 'forearm', 1, 3, 'faded', 0.0, 'tiny', ['emblem', 'geometric'], 'railroad', False, 'a tiny Railroad lantern'),
    ('RaiderSkullChest', ('emblem', 'raiders'), 'chest', 1, 7, 'fresh', 0.6, 'small', ['emblem', 'skull', 'crude'], 'raiders', False, 'a crude raider skull on the chest'),
    ('RaiderSkullBack', ('emblem', 'raiders'), 'upper_back', 0, 12, 'fresh', 0.5, 'large', ['emblem', 'skull', 'crude'], 'raiders', False, 'a raider skull on the back'),
    ('GunnersShoulder', ('emblem', 'gunners'), 'shoulder', -1, 6, 'fresh', 0.0, 'small', ['emblem', 'military', 'skull'], 'gunners', False, 'the Gunners crosshair on the shoulder'),
    ('GunnersArm', ('emblem', 'gunners'), 'forearm', 1, 5, 'fresh', 0.0, 'small', ['emblem', 'military'], 'gunners', False, 'the Gunners crosshair on the forearm'),
]
for name, spec, spot, side, width, ink, crude, size, style, emblem, adult, note in TATTOOS:
    if spot in ('forearm', 'upper_arm'):
        region = ['arm_r'] if side > 0 else ['arm_l']
    elif spot in ('thigh', 'thigh_back', 'calf'):
        region = ['leg_r'] if side > 0 else ['leg_l']
    else:
        region = [SPOT_REGION[spot]]
    tag = dict(kind='tattoo', regions=region, size=size, style=style, emblem=emblem, lore='fits', adult=adult,
               quality='ok', note=note)
    if name == 'TribalLowerBack':
        # The men's own draw came out a mask-like blob (alasdairn, 10-09: redo it); the women's was approved, so the
        # men wear the same design, replayed from her seed (1000 + her index, 142). Indices unchanged: F then M.
        add(f'Tattoo{name}', ('female',), 'decal', (spec, spot, side, width, ink, crude), 2048, tag, 1)
        add(f'Tattoo{name}', ('male',), 'decal', (('tribal', 1142), spot, side, width, ink, crude), 2048, tag, 1)
        continue
    add(f'Tattoo{name}', BOTH, 'decal', (spec, spot, side, width, ink, crude), 2048, tag, 1)

# ---- C-14 (owner, 2026-10-03): lewd marks for NPCs whose Rapport persona is vulgar -- crude, explicit, around the
# genitals and the arse ("don't be too soft"). Adult: the MCM adult switch turns every one of them off. Style "lewd"
# is what the persona step draws from (data/profiles.json "personas").
LEWD = ['lewd', 'sexual', 'script']
LEWD_F = [
    ('LewdEntry', ('arrow', 'ENTRY', 'stencil', 'down'), 'pubic', 0, 9, 'fresh', 0.3, 'small', LEWD, '"ENTRY" and an arrow down to her cunt'),
    ('LewdInsertHere', ('arrow', 'INSERT HERE', 'pirate', 'down'), 'pubic', 0, 11, 'fresh', 0.0, 'small', LEWD, '"INSERT HERE" and an arrow down'),
    ('LewdCumHere', ('arrow', 'CUM HERE', 'blackletter', 'down'), 'pubic', 0, 11, 'fresh', 0.0, 'small', LEWD, '"CUM HERE" and an arrow down'),
    ('LewdOpen247', ('arrow', 'OPEN 24/7', 'stencil', 'down'), 'pubic', 0, 11, 'faded', 0.5, 'small', LEWD, '"OPEN 24/7" over her cunt'),
    ('LewdBackDoor', ('arrow', 'Back Door', 'script', 'down'), 'tailbone', 0, 12, 'fresh', 0.0, 'small', LEWD, 'a "Back Door" tramp stamp, arrow down to her arse'),
    ('LewdSpreadMe', ('word', 'SPREAD ME', 'pirate', 0.0), 'butt', -1, 8, 'fresh', 0.3, 'small', LEWD, '"SPREAD ME" on a buttock'),
    ('LewdRideMe', ('word', 'RIDE ME', 'western', 0.0), 'inner_thigh', 1, 7, 'fresh', 0.0, 'small', LEWD, '"RIDE ME" on the inner thigh'),
    ('LewdFuckMe', ('arrow', 'FUCK ME', 'stencil', 'left'), 'inner_thigh', -1, 9, 'fresh', 0.5, 'small', LEWD, '"FUCK ME" and an arrow up the inner thigh'),
]
LEWD_M = [
    ('LewdSuck', ('arrow', 'SUCK', 'stencil', 'down'), 'pubic', 0, 8, 'fresh', 0.4, 'small', LEWD, '"SUCK" and an arrow down to his cock'),
    ('LewdCumDump', ('arrow', 'CUM DUMP', 'pirate', 'down'), 'tailbone', 0, 11, 'fresh', 0.3, 'small', LEWD, '"CUM DUMP" over his arse'),
    ('LewdBitch', ('word', 'BITCH', 'blackletter', 0.0), 'butt', 1, 7, 'fresh', 0.0, 'small', LEWD, '"BITCH" on a buttock'),
]
LEWD_BOTH = [
    ('LewdFreeUse', ('arrow', 'FREE USE', 'stencil', 'down'), 'pubic', 0, 11, 'fresh', 0.4, 'small', LEWD, '"FREE USE" and an arrow down'),
    ('LewdSlut', ('word', 'SLUT', 'stencil', 0.0), 'butt', 1, 7, 'fresh', 0.4, 'small', LEWD + ['degrading'], '"SLUT" on a buttock'),
    ('LewdWhore', ('word', 'WHORE', 'blackletter', 0.0), 'butt', -1, 8, 'fresh', 0.0, 'small', LEWD + ['degrading'], '"WHORE" on a buttock'),
    ('LewdTipJar', ('arrow', 'TIP JAR', 'western', 'down'), 'tailbone', 0, 10, 'faded', 0.3, 'small', LEWD, '"TIP JAR" over the arse'),
    ('LewdTally', ('tally', 17), 'hip', 1, 8, 'fresh', 0.7, 'small', LEWD, 'tally marks: seventeen so far'),
]
for sexes, rows in ((('female',), LEWD_F), (('male',), LEWD_M), (('female', 'male'), LEWD_BOTH)):
    for name, spec, spot, side, width, ink, crude, size, style, note in rows:
        region = {'pubic': ['pubic'], 'tailbone': ['butt'], 'butt': ['butt'], 'hip': ['pelvis'],
                  'inner_thigh': ['leg_r' if side > 0 else 'leg_l']}[spot]
        add(f'Tattoo{name}', sexes, 'decal', (spec, spot, side, width, ink, crude), 2048,
            dict(kind='tattoo', regions=region, size=size, style=style, emblem=None, lore='fits', adult=True,
                 quality='ok', note=note), 1)


# ---- C-15 (owner, 2026-10-03): all four new sets. Appended after everything above, so earlier seeds stay put.
ADULT = dict(ROUGH, adult=True)
# Captives and rough life
add('RopeWrists', BOTH, 'bindings', ('wrists', True), 2048, dict(ROUGH, kind='marks', regions=[], size='small', note='rope marks around the wrists'), 2)
add('RopeWristsHealed', BOTH, 'bindings', ('wrists', False), 2048, dict(ROUGH, kind='marks', regions=[], size='small', note='old rope marks on the wrists'), 1)
add('RopeAnkles', BOTH, 'bindings', ('ankles', True), 2048, dict(ROUGH, kind='marks', regions=[], size='small', note='rope marks around the ankles'), 1)
add('ShackleAnkles', BOTH, 'shackles', ('ankles',), 2048, dict(ROUGH, kind='marks', regions=[], size='small', note='shackle chafe on the ankles'), 1)
add('ShackleWrists', BOTH, 'shackles', ('wrists',), 2048, dict(ROUGH, kind='marks', regions=[], size='small', note='shackle chafe on the wrists'), 1)
# Retired 2026-10-10 (owner, on alasdairn's review): the row stays so every later template keeps its index and seed
add('Collar', BOTH, 'collar', (), 2048, dict(ADULT, kind='marks', regions=[], size='small', style=['degrading'], note="a collar's chafe around the neck", retired=True), 1)
add('GripArms', BOTH, 'grip_bruises', ('arms',), 2048, dict(ROUGH, kind='bruise', regions=[], size='small', note='finger bruises around the upper arms'), 2)
add('GripHips', BOTH, 'grip_bruises', ('hips',), 2048, dict(ADULT, kind='bruise', regions=[], size='small', style=['sexual', 'lewd'], note='finger bruises on the hips, held from behind'), 1)
add('CigBurns', BOTH, 'cigarette_burns', (False,), 2048, dict(ROUGH, kind='burn', regions=[], size='tiny', style=['degrading'], note='fresh cigarette burns'), 2)
add('CigBurnsHealed', BOTH, 'cigarette_burns', (True,), 2048, dict(ROUGH, kind='burn', regions=[], size='tiny', note='old cigarette burn scars'), 1)
add('BiteShoulder', BOTH, 'bites', (('shoulder',),), 2048, dict(ADULT, kind='marks', regions=[], size='small', style=['sexual'], note='a bite mark on the shoulder'), 1)
add('BiteBreast', F, 'bites', (('breast', 'neck'),), 2048, dict(ADULT, kind='marks', regions=[], size='small', style=['sexual', 'lewd'], note='bite marks on a breast and the neck'), 1)
add('BiteThigh', BOTH, 'bites', (('inner_thigh', 'butt'),), 2048, dict(ADULT, kind='marks', regions=[], size='small', style=['sexual', 'lewd'], note='bite marks on the inner thigh and a buttock'), 1)
add('HickeyNeck', BOTH, 'hickeys', (('neck', 'chest'),), 2048, dict(ADULT, kind='bruise', regions=[], size='small', style=['sexual', 'lewd'], note='hickeys on the neck and chest'), 2)
add('HickeyThigh', BOTH, 'hickeys', (('inner_thigh', 'belly'),), 2048, dict(ADULT, kind='bruise', regions=[], size='small', style=['sexual', 'lewd'], note='hickeys on the inner thighs and low on the belly'), 1)
KISS = dict(ADULT, kind='makeup', regions=[], size='small', style=['sexual', 'lewd'])
add('KissRed', F, 'kisses', ('red', (('butt', 1), ('butt', -1), ('inner_thigh', 1))), 2048, dict(KISS, note='red lipstick kisses on the buttocks and a thigh'), 1)
add('KissPink', F, 'kisses', ('pink', (('chest', 1), ('belly', 0), ('inner_thigh', -1))), 2048, dict(KISS, note='pink lipstick kisses down the body'), 1)
add('KissPlum', F, 'kisses', ('plum', (('butt', -1), ('hip', 1), ('thigh', 1))), 2048, dict(KISS, note='dark lipstick kisses'), 1)
add('KissRed', M, 'kisses', ('red', (('butt', 1), ('belly', 0), ('inner_thigh', -1))), 2048, dict(KISS, note='red lipstick kisses'), 1)
add('KissPink', M, 'kisses', ('pink', (('chest', -1), ('shoulder', 1), ('butt', -1))), 2048, dict(KISS, note='pink lipstick kisses'), 1)
SCRAWL = dict(ADULT, kind='marks', regions=[], size='small', style=['lewd', 'degrading', 'script'])
SCRAWLS = [
    (BOTH, 'MarkerNext', ((('arrow', 'NEXT', 'pubic', 0, 9),), 'marker'), '"NEXT" and an arrow down, in marker'),
    (BOTH, 'MarkerUsed', ((('word', 'USED', 'thigh', 1, 7), ('tally', '8', 'thigh', -1, 6)), 'marker'), '"USED" and a tally on the thighs, in marker'),
    (BOTH, 'MarkerTenCaps', ((('word', '10 CAPS', 'lower_back', 0, 11),), 'marker_red'), 'a price, "10 CAPS", in red marker'),
    (BOTH, 'MarkerSlave', ((('word', 'SLAVE', 'chest', 0, 10),), 'marker'), '"SLAVE" across the chest, in marker'),
    (BOTH, 'MarkerCumRag', ((('word', 'CUM RAG', 'butt', 1, 8),), 'marker_blue'), '"CUM RAG" on a buttock, in marker'),
    (F, 'MarkerFree', ((('arrow', 'FREE', 'pubic', 0, 8), ('word', 'RENT ME', 'butt', -1, 7)), 'marker'), '"FREE" with an arrow and "RENT ME", in marker'),
    (F, 'MarkerDirtyGirl', ((('word', 'DIRTY GIRL', 'belly', 0, 12),), 'marker_red'), '"DIRTY GIRL" across the belly, in red marker'),
]
for sexes, name, args, note in SCRAWLS:
    add(name, sexes, 'scrawl', args, 2048, dict(SCRAWL, note=note), 1)
# Faction flavour
add('RitualCuts', BOTH, 'ritual_cuts', (False,), 2048, dict(ROUGH, kind='scar', regions=[], size='small', emblem='disciples', note="the Disciples' ritual cuts, healed"), 2)
add('RitualCutsFresh', BOTH, 'ritual_cuts', (True,), 2048, dict(ROUGH, kind='wound', regions=[], size='small', emblem='disciples', note="the Disciples' ritual cuts, fresh"), 1)
add('BloodyHands', BOTH, 'bloody_hands', ((('chest', 1), ('belly', 0)),), 2048, dict(ROUGH, kind='blood', regions=[], size='medium', emblem='disciples', note='bloody handprints on the chest and belly'), 1)
add('BloodyHandsThigh', BOTH, 'bloody_hands', ((('chest', -1), ('thigh', 1)),), 2048, dict(ROUGH, kind='blood', regions=[], size='medium', emblem='disciples', note='bloody handprints on the chest and a thigh'), 1)
add('RadSores', BOTH, 'rad_sores', (), 2048, dict(ROUGH, kind='burn', regions=[], size='medium', emblem='atom', note='radiation sores'), 2)
add('AtomScar', BOTH, 'scar_decal', (('emblem', 'atom'), 'chest', 0, 8), 2048, dict(ROUGH, kind='scar', regions=['chest'], size='medium', emblem='atom', note='the Atom cut into the chest'), 1)
add('BulletScars', BOTH, 'bullet_scars', ((1, 3),), 2048, dict(ROUGH, kind='scar', regions=[], size='tiny', note='healed bullet wounds'), 2)
add('Shrapnel', BOTH, 'shrapnel', (), 2048, dict(ROUGH, kind='scar', regions=[], size='small', note='shrapnel scars down one side'), 1)
add('LaserBurn', BOTH, 'laser_burn', (), 2048, dict(ROUGH, kind='burn', regions=[], size='small', note='a laser burn scar'), 2)
add('BurnScar', BOTH, 'burn_scar', (), 2048, dict(ROUGH, kind='burn', regions=[], size='medium', note='an old burn scar'), 1)
for colour in ('green', 'purple', 'pink', 'blue'):
    add(f'PackPaint{colour.title()}', BOTH, 'pack_paint', (colour,), 2048, dict(ROUGH, kind='makeup', regions=[], size='large', emblem='pack', note=f"the Pack's {colour} body paint"), 1)
FLAVOUR = [
    ('GunnersTally', ('tally', 13), 'forearm', 1, 6, 'fresh', 0.5, 'small', ['military', 'crude'], 'gunners', False, 'a kill tally on the forearm'),
    ('GunnersTallyArm', ('tally', 23), 'upper_arm', -1, 7, 'faded', 0.5, 'small', ['military', 'crude'], 'gunners', False, 'a long kill tally on the upper arm'),
    ('AceSpades', ('card',), 'forearm', 1, 4.5, 'fresh', 0.0, 'small', ['gambling'], None, False, 'the ace of spades'),
    ('Dice', ('dice',), 'upper_arm', -1, 5.5, 'fresh', 0.0, 'small', ['gambling'], None, False, 'a pair of dice'),
    ('Lucky', ('lucky',), 'chest', -1, 6, 'fresh', 0.0, 'small', ['gambling', 'script'], None, False, 'a horseshoe, LUCKY'),
    ('LuckyBack', ('lucky',), 'upper_back', 0, 10, 'faded', 0.0, 'medium', ['gambling', 'script'], None, False, 'a big LUCKY horseshoe on the back'),
    ('Dollar', ('dollar',), 'shoulder', 1, 5, 'fresh', 0.0, 'small', ['gambling'], None, False, 'a dollar sign in stars'),
    ('Vault81', ('vault', 81), 'upper_arm', 1, 5.5, 'fresh', 0.0, 'small', ['emblem'], 'vault_tec', False, 'Vault 81 in the gear'),
    ('Vault81Word', ('word', 'VAULT 81', 'stencil', 0.0), 'forearm', -1, 7, 'faded', 0.0, 'small', ['script', 'emblem'], 'vault_tec', False, '"VAULT 81" on the forearm'),
]
for name, spec, spot, side, width, ink, crude, size, style, emblem, adult, note in FLAVOUR:
    region = (['arm_r'] if side > 0 else ['arm_l']) if spot in ('forearm', 'upper_arm') else [SPOT_REGION[spot]]
    add(f'Tattoo{name}', BOTH, 'decal', (spec, spot, side, width, ink, crude), 2048,
        dict(kind='tattoo', regions=region, size=size, style=style, emblem=emblem, lore='fits', adult=adult, quality='ok', note=note), 1)
# Ordinary life
add('TanTshirt', BOTH, 'tan_lines', ('tshirt',), 1024, dict(ROUGH, kind='tan', regions=[], size='full', note="a farmer's tan"), 1)
add('TanTank', BOTH, 'tan_lines', ('tank',), 1024, dict(ROUGH, kind='tan', regions=[], size='full', note='tank-top tan lines'), 1)
add('TanBikini', F, 'tan_lines', ('bikini',), 1024, dict(ROUGH, kind='tan', regions=[], size='full', note='bikini tan lines'), 1)
add('TanShorts', M, 'tan_lines', ('shorts',), 1024, dict(ROUGH, kind='tan', regions=[], size='full', note='a tan with shorts lines'), 1)
add('Sunburn', BOTH, 'sunburn', (), 2048, dict(ROUGH, kind='tan', regions=[], size='large', note='sunburn, peeling'), 2)
add('Mud', BOTH, 'mud', (0.6,), 2048, dict(ROUGH, kind='dirt', regions=[], size='medium', note='mud on the legs'), 2)
add('AgeSpots', BOTH, 'age_spots', (), 2048, dict(ROUGH, kind='skin', regions=[], size='small', note='age spots'), 2)
add('Varicose', BOTH, 'varicose', (), 2048, dict(ROUGH, kind='skin', regions=[], size='small', note='varicose and spider veins'), 1)
add('Cellulite', F, 'cellulite', (), 1024, dict(ROUGH, kind='skin', regions=[], size='medium', note='cellulite'), 2)
for which, sexes in (('appendix', BOTH), ('caesarean', F), ('sternum', BOTH), ('knee', BOTH)):
    add(f'Surgery{which.title()}', sexes, 'surgery_scar', (which,), 2048, dict(ROUGH, kind='scar', regions=[], size='small', note=f'a surgery scar ({which})'), 1)
for colour in ('brown', 'black'):
    add(f'BackHair{colour.title()}', M, 'back_hair', (colour,), 2048, dict(ROUGH, kind='body_hair', regions=['back'], size='large', note=f'back hair, {colour}'), 1)
    add(f'HappyTrail{colour.title()}', M, 'happy_trail', (colour,), 2048, dict(ROUGH, kind='body_hair', regions=[], size='small', note=f'a happy trail, {colour}'), 1)
    add(f'Underarm{colour.title()}', F, 'underarm_hair', (colour,), 2048, dict(ROUGH, kind='body_hair', regions=[], size='tiny', note=f'unshaved underarms, {colour}'), 1)
AUBURN, BLOND = (0.32, 0.15, 0.08), (0.55, 0.42, 0.26)
add('PubicFullAuburn', M, 'pubic_hair', ('full', 2048, AUBURN), 2048, dict(ROUGH, kind='pubic_hair', regions=['pubic'], size='large', note='full pubic hair, auburn'), 1)
add('PubicFullBlond', M, 'pubic_hair', ('full', 2048, BLOND), 2048, dict(ROUGH, kind='pubic_hair', regions=['pubic'], size='large', note='full pubic hair, blond'), 1)
add('PubicTrimBlond', M, 'pubic_hair', ('trim', 2048, BLOND), 2048, dict(ROUGH, kind='pubic_hair', regions=['pubic'], size='small', note='trimmed pubic hair, blond'), 1)
# Wrapped tattoos: (name, design, where, side, height, ink, crude, size, style, sexes, note)
WRAPS = [
    ('ArmbandBarbed', ('barbed',), 'upper_arm', 1, 2.2, 'fresh', 0.3, 'small', ['crude', 'tribal'], BOTH, 'a barbed-wire armband'),
    ('ArmbandTribal', ('band', 0), 'upper_arm', -1, 2.4, 'fresh', 0.0, 'small', ['tribal'], BOTH, 'a tribal armband'),
    ('ArmbandKnots', ('band', 1), 'forearm', 1, 2.0, 'faded', 0.0, 'small', ['geometric'], BOTH, 'a knotwork band on the forearm'),
    ('AnkleChain', ('chain',), 'ankle', -1, 1.2, 'fresh', 0.0, 'tiny', ['geometric'], BOTH, 'a chain round the ankle'),
    ('ThighGarter', ('garter',), 'thigh', 1, 2.6, 'fresh', 0.0, 'small', ['floral', 'pinup'], F, 'a lace garter round the thigh'),
    ('SleeveTribal', ('sleeve',), 'forearm', -1, 9, 'fresh', 0.0, 'large', ['tribal'], BOTH, 'a tribal sleeve on the forearm'),
    ('SleeveCalf', ('sleeve',), 'calf', 1, 9, 'fresh', 0.0, 'large', ['tribal'], BOTH, 'a tribal sleeve on the calf'),
]
for name, spec, where, side, height, ink, crude, size, style, sexes, note in WRAPS:
    region = (['arm_r'] if side > 0 else ['arm_l']) if where in ('upper_arm', 'forearm', 'wrist') else (['leg_r'] if side > 0 else ['leg_l'])
    add(f'Tattoo{name}', sexes, 'wrap', (spec, where, side, height, ink, crude), 2048,
        dict(kind='tattoo', regions=region, size=size, style=style, emblem=None, lore='fits', adult=False, quality='ok', note=note), 1)
# Nails: the hands mesh, LooksMenu slot 4 (hands.py)
NAILS = dict(ROUGH, kind='nails', regions=['hand_l', 'hand_r'], size='tiny')
for style, chipped, sexes in (('red', False, F), ('black', False, F), ('purple', False, F), ('pink', False, F),
                              ('red', True, F), ('black', True, BOTH), ('dirty', False, BOTH)):
    note = 'dirty nails' if style == 'dirty' else f'{"chipped " if chipped else ""}{style} nails'
    add(f'Nails{style.title()}{"Chipped" if chipped else ""}', sexes, 'nails', (style, chipped), 1024, dict(NAILS, note=note), 1)
HAND_PAINTERS = {'nails', 'pack_hands', 'plated_hands', 'panels_hands', 'panel_lines_hands', 'glow_hands'}
# Marks that belong AT a seam with the head or hands (seams.py): every other body mark fades out before them.
SEAM_EXEMPT = {'collar', 'bindings', 'shackles'}
# LIT overlays (synthskin.py's plated variant): a .bgsm, LooksMenu's lighting layer -- its own colour, mostly opaque,
# with a sheen -- not a multiply. The painter returns (diffuse RGBA, spec: specular + smoothness), not (rgb, alpha).
LIT_PAINTERS = {'plated_body', 'plated_hands', 'panels_body', 'panels_hands'}
# GLOW overlays (synth55413's Glow Lines): an UNLIT alpha-blended material (glow_bgem), so their colours glow as the
# pack's lines are meant to -- the very thing a skin mark must not do. The painter returns RGBA (colour, opacity).
GLOW_PAINTERS = {'glow_body', 'glow_hands'}

# ---- C-17 (owner, 2026-10-03): our own art tattoos, traditional flash (flash.py), so every faction's tattoo styles
# have our own art and the LoversLab packs are optional extra variety. Appended last: earlier seeds stay put.
# (name, motif, motif args, spot, side, width, faded, crude, size, styles)
FLASH = [
    ('Rose', 'rose', (), 'forearm', 1, 5.0, False, 0.0, 'small', ['floral']),
    ('RoseChest', 'rose', (), 'chest', -1, 5.0, False, 0.0, 'small', ['floral']),
    ('RoseThigh', 'rose', (), 'thigh', 1, 6.5, True, 0.0, 'medium', ['floral']),
    ('RoseYellow', 'rose', ((226, 178, 44),), 'shoulder', -1, 5.0, False, 0.0, 'small', ['floral']),
    ('Skull', 'skull', (), 'forearm', -1, 4.5, False, 0.2, 'small', ['skull']),
    ('SkullBack', 'skull', (), 'upper_back', 0, 9.0, True, 0.2, 'medium', ['skull']),
    ('SkullBones', 'skull_bones', (), 'chest', 0, 8.0, False, 0.3, 'medium', ['skull', 'crude']),
    ('SkullCalf', 'skull', ((170, 28, 32),), 'calf', 1, 5.0, False, 0.0, 'small', ['skull']),
    ('Dagger', 'dagger', (), 'forearm', 1, 3.2, False, 0.0, 'small', ['crude', 'military']),
    ('DaggerCalf', 'dagger', ((36, 72, 150),), 'calf', -1, 3.6, True, 0.0, 'small', ['crude']),
    ('HeartMom', 'heart_banner', ('MOM',), 'upper_arm', 1, 5.5, True, 0.0, 'small', ['script', 'floral']),
    ('HeartTrueLove', 'heart_banner', ('TRUE LOVE',), 'chest', 1, 6.0, False, 0.0, 'small', ['script', 'pinup']),
    ('HeartNuka', 'heart_banner', ('NUKA',), 'hip', -1, 5.0, False, 0.0, 'small', ['script', 'cartoon']),
    ('SwallowPair', 'swallow_pair', (), 'chest', 0, 12.0, False, 0.0, 'medium', ['animal']),
    ('Swallow', 'swallow', (), 'hip', 1, 5.0, False, 0.0, 'small', ['animal']),
    ('SwallowNeck', 'swallow', ((170, 28, 32),), 'neck_back', 0, 4.0, False, 0.0, 'tiny', ['animal']),
    ('Anchor', 'anchor', (), 'forearm', -1, 4.0, True, 0.0, 'small', ['military']),
    ('AnchorCalf', 'anchor', (), 'calf', -1, 4.5, False, 0.0, 'small', ['military']),
    ('Snake', 'snake', (), 'forearm', 1, 5.5, False, 0.0, 'small', ['animal']),
    ('SnakeThigh', 'snake', ((36, 72, 150),), 'thigh', -1, 7.0, False, 0.0, 'medium', ['animal']),
    ('Web', 'web', (), 'upper_arm', 1, 5.0, True, 0.3, 'small', ['crude']),
    ('WebShoulder', 'web', (), 'shoulder', -1, 6.0, False, 0.2, 'small', ['crude', 'geometric']),
    ('Spider', 'spider', (), 'neck_back', 0, 3.0, False, 0.2, 'tiny', ['animal', 'crude']),
    ('SpiderArm', 'spider', (), 'forearm', -1, 3.0, False, 0.0, 'tiny', ['animal']),
    ('NauticalStar', 'nautical_star', (), 'shoulder', 1, 4.0, False, 0.0, 'small', ['geometric', 'military']),
    ('NauticalStarHip', 'nautical_star', ((36, 72, 150),), 'hip', -1, 3.6, False, 0.0, 'tiny', ['geometric']),
    ('Lightning', 'lightning', (), 'forearm', -1, 3.0, False, 0.0, 'tiny', ['geometric']),
    ('MushroomCloud', 'mushroom_cloud', (), 'upper_back', 0, 9.0, False, 0.0, 'medium', ['religious', 'cartoon']),
    ('MushroomCloudArm', 'mushroom_cloud', (), 'upper_arm', -1, 5.0, True, 0.2, 'small', ['religious', 'crude']),
    ('Radiation', 'radiation', (), 'shoulder', -1, 4.5, False, 0.0, 'small', ['geometric', 'religious']),
    ('NukaCap', 'nuka_cap', (), 'forearm', 1, 4.0, False, 0.0, 'small', ['cartoon']),
    ('Cherries', 'cherries', (), 'hip', 1, 4.0, False, 0.0, 'small', ['pinup', 'cartoon']),
    ('Eye', 'eye', (), 'upper_back', 0, 7.0, False, 0.0, 'medium', ['religious', 'geometric']),
    ('Flames', 'flames', (), 'calf', -1, 7.0, False, 0.0, 'small', ['tribal', 'crude']),
    ('FlamesArm', 'flames', (True,), 'forearm', 1, 6.0, False, 0.0, 'small', ['tribal']),   # flipped: rising to the elbow
    ('Wolf', 'wolf', (), 'upper_arm', -1, 5.5, False, 0.0, 'small', ['animal', 'geometric']),
    ('WolfBack', 'wolf', (), 'upper_back', 0, 10.0, False, 0.0, 'medium', ['animal', 'geometric']),
    ('Eagle', 'eagle', (), 'chest', 0, 22.0, False, 0.0, 'medium', ['animal', 'military']),
    ('EagleBack', 'eagle', (), 'upper_back', 0, 24.0, False, 0.0, 'large', ['animal', 'military']),  # across the shoulders, as alasdairn's reference
    ('Koi', 'koi', (), 'thigh', 1, 7.0, False, 0.0, 'medium', ['animal', 'floral']),
    ('KoiCalf', 'koi', ((170, 28, 32),), 'calf', -1, 5.0, False, 0.0, 'small', ['animal']),
    ('Butterfly', 'butterfly', (), 'lower_back', 0, 6.0, False, 0.0, 'small', ['animal', 'floral']),
    ('ButterflyHip', 'butterfly', ((96, 46, 130),), 'hip', 1, 4.0, False, 0.0, 'small', ['animal', 'floral']),
    ('Revolver', 'revolver', (), 'hip', -1, 12.0, False, 0.0, 'small', ['military', 'crude']),
    ('Grenade', 'grenade', (), 'forearm', -1, 3.5, False, 0.0, 'tiny', ['military']),
    ('Tombstone', 'tombstone', (), 'calf', 1, 4.5, True, 0.0, 'small', ['skull', 'script']),
    ('EightBall', 'eight_ball', (), 'forearm', 1, 3.5, False, 0.0, 'tiny', ['gambling', 'cartoon']),
    ('Compass', 'compass', (), 'forearm', -1, 4.5, False, 0.0, 'small', ['geometric']),
    ('CompassBack', 'compass', (), 'upper_back', 0, 9.0, True, 0.0, 'medium', ['geometric']),
]
DETAILED = {'eagle', 'swallow', 'swallow_pair', 'revolver', 'flames'}  # fine linework: 4096 (owner, 2026-10-09)
for name, motif, margs, spot, side, width, faded, crude, size, style in FLASH:
    region = (['arm_r'] if side > 0 else ['arm_l']) if spot in ('forearm', 'upper_arm') else \
        ((['leg_r'] if side > 0 else ['leg_l']) if spot in ('thigh', 'calf') else [SPOT_REGION[spot]])
    add(f'Flash{name}', BOTH, 'flash', (motif, margs, spot, side, width, faded, crude), 4096 if motif in DETAILED else 2048,
        dict(kind='tattoo', regions=region, size=size, style=style, emblem=None, lore='fits', adult=False, quality='ok',
             note=f'flash: {motif.replace("_", " ")}'), 1)

# ---- 2026-10-03 (owner: "especially important"): areolas centred on the measured nipple, in four tones and in
# small and large; the earlier three keep their random size. Appended last: earlier seeds stay put.
add('NipplesRose', F, 'nipples', ('rose', True), 2048, dict(ROUGH, kind='nipple', regions=['breasts'], size='small', note='rose areolas'), 1)
for tone in ('pink', 'rose', 'brown', 'dark'):
    for label, size in (('Small', 1.35), ('Large', 2.15)):
        add(f'Nipples{tone.title()}{label}', F, 'nipples', (tone, True, size), 2048,
            dict(ROUGH, kind='nipple', regions=['breasts'], size='small' if label == 'Small' else 'medium',
                 note=f'{label.lower()} {tone} areolas'), 1)

# ---- 2026-10-03 (owner: "the accent on the realistic module"): the realism layer in real variety, and the kinds
# still missing -- skin.py. Appended last: earlier seeds stay put. Painter names 'skin.<fn>' (paint() dispatch).
R = ROUGH
MOLE_VARIANTS = [  # name, args (count, size, tone, zone, clusters, raised), note
    ('MolesScattered', ((25, 50), (0.06, 0.16), 'brown', 'everywhere', 0, False), 'scattered small moles'),
    ('MolesFewLarge', ((4, 9), (0.18, 0.32), 'dark', 'everywhere', 0, True), 'a few large raised moles'),
    ('MolesClustered', ((25, 45), (0.06, 0.18), 'brown', 'everywhere', 4, False), 'moles in clusters'),
    ('MolesBack', ((20, 40), (0.06, 0.2), 'dark', 'back', 0, False), 'moles over the back'),
    ('MolesFront', ((12, 28), (0.06, 0.18), 'brown', 'front', 0, False), 'moles on the chest and belly'),
    ('MolesLight', ((20, 45), (0.07, 0.2), 'light', 'everywhere', 0, False), 'light-brown flat moles'),
    ('MolesMany', ((60, 110), (0.04, 0.13), 'brown', 'everywhere', 0, False), 'many small moles'),
    ('MolesRaisedDark', ((8, 18), (0.12, 0.24), 'dark', 'upper', 0, True), 'dark raised moles, upper body'),
]
for name, args, note in MOLE_VARIANTS:
    add(name, F, 'moles_zoned', args, 2048, dict(R, kind='mole', regions=[], size='tiny', note=note), 2)
    add(name, M, 'moles_zoned', args, 2048, dict(R, kind='mole', regions=[], size='tiny', note=note), 1)
add('CherryAngiomas', BOTH, 'cherry_angiomas', (), 2048, dict(R, kind='mole', regions=[], size='tiny', note='tiny red cherry angiomas'), 2)
add('SunSpots', BOTH, 'skin.sun_spots', (0.5,), 2048, dict(R, kind='freckles', regions=[], size='small', note='sun spots on the shoulders'), 1)
add('SunSpotsHeavy', BOTH, 'skin.sun_spots', (1.0,), 2048, dict(R, kind='freckles', regions=[], size='medium', note='heavy sun spots'), 1)
add('PortWine', BOTH, 'port_wine', (3.5,), 2048, dict(R, kind='birthmark', regions=[], size='medium', note='a port-wine stain'), 2)
add('PortWineLarge', BOTH, 'port_wine', (6.0,), 2048, dict(R, kind='birthmark', regions=[], size='large', note='a large port-wine stain'), 1)
add('CafeAuLait', BOTH, 'skin.cafe_au_lait', ((2, 5),), 2048, dict(R, kind='birthmark', regions=[], size='small', note='cafe-au-lait spots'), 2)
add('MongolianSpot', BOTH, 'skin.mongolian_spot', (), 2048, dict(R, kind='birthmark', regions=['lower_back'], size='medium', note='a slate-blue birthmark low on the back'), 1)
add('LineaNigra', F, 'skin.linea_nigra', (0.30,), 2048, dict(R, kind='skin', regions=[], size='small', note='a faint pregnancy line'), 1)
add('LineaNigraDark', F, 'skin.linea_nigra', (0.5,), 2048, dict(R, kind='skin', regions=[], size='small', note='a dark pregnancy line'), 1)
add('FlushChest', BOTH, 'flush', ('chest',), 2048, dict(R, kind='skin', regions=[], size='medium', note='blotchy redness on the chest'), 2)
add('FlushButtocks', BOTH, 'flush', ('buttocks',), 2048, dict(R, kind='skin', regions=[], size='medium', note='blotchy redness on the buttocks'), 1)
add('KeratosisArms', BOTH, 'skin.flush', ('arms',), 2048, dict(R, kind='skin', regions=[], size='small', note='rough red bumps on the upper arms'), 1)
add('Goosebumps', BOTH, 'skin.goosebumps', ('arms',), 2048, dict(R, kind='skin', regions=[], size='medium', note='goosebumps on the arms'), 1)
add('GoosebumpsAll', BOTH, 'skin.goosebumps', ('arms_legs',), 2048, dict(R, kind='skin', regions=[], size='large', note='goosebumps on arms and legs'), 1)
# scars -- women had none of ours; both get lengths, widths, ages
for name, args, n_f, n_m, note in (
        ('Scar', ((1, 3), (3.5, 8.0), (0.25, 0.45), False, 'everywhere', 'old'), 3, 0, 'healed scars'),
        ('ScarStitched', ((1, 2), (3.0, 6.0), (0.25, 0.4), True, 'everywhere', 'old'), 2, 0, 'stitched scars'),
        ('ScarThin', ((2, 5), (2.0, 5.0), (0.12, 0.2), False, 'everywhere', 'old'), 2, 2, 'thin pale scars'),
        ('ScarLong', ((1, 1), (9.0, 14.0), (0.3, 0.5), False, 'upper', 'old'), 1, 2, 'one long scar'),
        ('ScarNewer', ((1, 2), (3.0, 7.0), (0.25, 0.4), False, 'everywhere', 'newer'), 2, 2, 'newer pink scars'),
        ('ScarArms', ((2, 4), (1.5, 4.0), (0.15, 0.3), False, 'arms', 'old'), 1, 2, 'scars on the arms'),
        ('ScarLegs', ((2, 4), (2.0, 5.0), (0.2, 0.35), False, 'legs', 'old'), 1, 1, 'scars on the legs')):
    if n_f:
        add(name, F, 'skin.scars', args, 2048, dict(R, kind='scar', regions=[], size='small', note=note), n_f)
    if n_m:
        add(name if name not in ('Scar', 'ScarStitched') else name + 'More', M, 'skin.scars', args, 2048,
            dict(R, kind='scar', regions=[], size='small', note=note), n_m)
add('Keloid', BOTH, 'skin.keloid', ('chest',), 2048, dict(R, kind='scar', regions=['chest'], size='small', note='a keloid scar on the chest'), 1)
add('KeloidArm', BOTH, 'skin.keloid', ('arms',), 2048, dict(R, kind='scar', regions=[], size='small', note='a keloid scar on an arm'), 1)
add('Vaccination', BOTH, 'skin.vaccination', (-1, 1), 2048, dict(R, kind='scar', regions=['arm_l'], size='tiny', note='a smallpox vaccination scar'), 1)
add('VaccinationTwo', BOTH, 'skin.vaccination', (-1, 2), 2048, dict(R, kind='scar', regions=['arm_l'], size='tiny', note='two vaccination scars'), 1)
add('BiteScarDog', BOTH, 'skin.bite_scar', ('dog',), 2048, dict(R, kind='scar', regions=[], size='small', note='a healed dog bite'), 2)
add('BiteScarHuman', BOTH, 'skin.bite_scar', ('human',), 2048, dict(R, kind='scar', regions=[], size='small', note='a healed human bite'), 1)
# freckles, pores, stretch marks, acne -- in variety
for name, args, note in (('FrecklesShoulders', (0.5, 'shoulders'), 'freckles on the shoulders'),
                         ('FrecklesDense', (1.0, 'upper'), 'dense freckles'),
                         ('FrecklesFaint', (0.25, 'upper'), 'a few faint freckles'),
                         ('FrecklesArms', (0.6, 'arms'), 'freckled arms'),
                         ('FrecklesEverywhere', (0.9, 'everywhere'), 'freckles all over'),
                         ('FrecklesGinger', (1.0, 'everywhere', (0.03, 0.08), 'ginger'), 'ginger freckles all over'),
                         ('FrecklesDark', (0.6, 'upper', (0.03, 0.07), 'medium'), 'darker freckles')):
    add(name, BOTH, 'skin.freckles', args, 2048, dict(R, kind='freckles', regions=[], size='medium', note=note), 1)
add('PoresFine', BOTH, 'skin.pores', (0.6, 9.0), 2048, dict(R, kind='skin', regions=[], size='full', note='fine skin texture'), 1)
add('PoresCoarse', BOTH, 'skin.pores', (0.9, 4.0), 2048, dict(R, kind='skin', regions=[], size='full', note='coarse skin texture'), 1)
for zone in ('hips', 'belly', 'breasts', 'thighs', 'buttocks', 'shoulders'):
    sexes = F if zone == 'breasts' else (M if zone == 'shoulders' else BOTH)
    for fresh in (False, True):
        add(f'Stretch{zone.title()}{"Fresh" if fresh else "Old"}', sexes, 'skin.stretch', (zone, fresh), 2048,
            dict(R, kind='skin', regions=[], size='small', note=f'{"fresh" if fresh else "old"} stretch marks, {zone}'), 1)
for zone, amount in (('back', 0.7), ('chest', 0.5), ('buttocks', 0.5), ('shoulders', 0.6), ('back', 0.25)):
    add(f'Acne{zone.title()}{"Light" if amount < 0.4 else ""}', BOTH, 'skin.acne', (zone, amount), 2048,
        dict(R, kind='acne', regions=[], size='small', note=f'{"light " if amount < 0.4 else ""}acne, {zone}'), 1)
# pubic hair: more colours and styles
for colour in ('ginger', 'lightbrown', 'darkbrown', 'grey'):
    add(f'PubicNatural{colour.title()}', F, 'pubic_female', ('natural', colour), 2048, dict(R, kind='pubic_hair', regions=['pubic'], size='large', note=f'natural pubic hair, {colour}'), 1)
for style, colours, size in (('bushy', ('brown', 'black', 'ginger', 'darkbrown'), 'large'),
                             ('bikini', ('brown', 'black', 'blond', 'ginger'), 'small'),
                             ('stubble', ('darkbrown', 'lightbrown'), 'small'),
                             ('heart', ('brown', 'black'), 'small')):
    for colour in colours:
        add(f'Pubic{style.title()}{colour.title()}', F, 'skin.pubic_female', (style, colour), 2048,
            dict(R, kind='pubic_hair', regions=['pubic'], size=size, note=f'{style} pubic hair, {colour}'), 1)
for colour in ('ginger', 'darkbrown', 'lightbrown'):
    add(f'PubicFull{colour.title()}', M, 'pubic_hair', ('full', 2048, HAIR_RGB[colour]), 2048, dict(R, kind='pubic_hair', regions=['pubic'], size='large', note=f'full pubic hair, {colour}'), 1)
    add(f'PubicTrim{colour.title()}', M, 'pubic_hair', ('trim', 2048, HAIR_RGB[colour]), 2048, dict(R, kind='pubic_hair', regions=['pubic'], size='small', note=f'trimmed pubic hair, {colour}'), 1)
# body hair: chest patterns and colours, limbs, backs; women's fine trail
for pattern in ('light', 'sternum', 'heavy', 'full'):
    for colour in (('brown', 'black', 'ginger', 'blond') if pattern != 'full' else ('ginger', 'blond', 'darkbrown')):
        add(f'Chest{pattern.title()}{colour.title()}', M, 'skin.chest_hair', (pattern, colour), 2048,
            dict(R, kind='body_hair', regions=['chest'], size='medium', note=f'{pattern} chest hair, {colour}'), 1)
for colour, amount in (('blond', 1.0), ('ginger', 1.0), ('black', 1.4), ('brown', 0.5)):
    add(f'LimbHair{colour.title()}{"Heavy" if amount > 1.2 else ("Light" if amount < 0.8 else "")}', M, 'skin.limb_hair', (colour, amount), 2048,
        dict(R, kind='body_hair', regions=[], size='medium', note=f'arm and leg hair, {colour}'), 1)
for colour, amount in (('brown', 0.5), ('black', 1.0), ('grey', 0.7)):
    add(f'BackHair{colour.title()}{"Light" if amount < 0.8 else "Heavy"}', M, 'skin.back_hair', (colour, amount), 2048,
        dict(R, kind='body_hair', regions=['back'], size='large', note=f'back hair, {colour}'), 1)
for colour in ('brown', 'blond', 'ginger'):
    add(f'Underarm{colour.title()}More', F, 'underarm_hair', (colour,), 2048, dict(R, kind='body_hair', regions=[], size='tiny', note=f'unshaved underarms, {colour}'), 1)
add('TrailFemale', F, 'skin.female_trail', ('brown',), 2048, dict(R, kind='body_hair', regions=[], size='tiny', note='a faint line of hair below the navel'), 1)
add('TrailFemaleDark', F, 'skin.female_trail', ('darkbrown',), 2048, dict(R, kind='body_hair', regions=[], size='tiny', note='a darker line of hair below the navel'), 1)
# sun: strengths and cuts
for cut, strengths, sexes in (('tshirt', (0.2, 0.45), BOTH), ('sleeve34', (0.32,), BOTH), ('tank', (0.2, 0.45), BOTH),
                              ('bikini', (0.2, 0.45), F), ('onepiece', (0.32, 0.45), F), ('shorts', (0.45,), M)):
    for k, st in enumerate(strengths):
        add(f'Tan{cut.title()}{"Light" if st < 0.3 else ("Dark" if st > 0.4 else "")}', sexes, 'tan_lines', (cut, st), 1024,
            dict(R, kind='tan', regions=[], size='full', note=f'{cut} tan lines'), 1)
add('SunburnMild', BOTH, 'sunburn', (0.55, False), 2048, dict(R, kind='tan', regions=[], size='large', note='mild sunburn'), 1)
add('SunburnSevere', BOTH, 'sunburn', (1.4, True), 2048, dict(R, kind='tan', regions=[], size='large', note='severe sunburn, peeling'), 1)
# the rest, heavier and lighter
add('AgeSpotsHeavy', BOTH, 'skin.sun_spots', (1.3,), 2048, dict(R, kind='skin', regions=[], size='medium', note='heavy age spots'), 1)
add('VaricoseHeavy', BOTH, 'varicose', (), 2048, dict(R, kind='skin', regions=[], size='small', note='varicose veins'), 1)
add('CelluliteMore', F, 'cellulite', (), 1024, dict(R, kind='skin', regions=[], size='medium', note='cellulite'), 2)
for tone in ('pink', 'rose', 'brown', 'dark'):
    for label, size in (('Small', 0.6), ('Large', 1.15)):
        add(f'Nipples{tone.title()}{label}', M, 'nipples', (tone, False, size), 2048,
            dict(R, kind='nipple', regions=['chest'], size='tiny', note=f'{label.lower()} {tone} nipples'), 1)
# 0.1.6: grey hair had one pubic template for women and no body hair (the review): the old get their own range.
add('PubicTrimmedGrey', F, 'pubic_female', ('trimmed', 'grey'), 2048, dict(R, kind='pubic_hair', regions=['pubic'], size='small', note='trimmed pubic hair, grey'), 1)
add('PubicBikiniGrey', F, 'skin.pubic_female', ('bikini', 'grey'), 2048, dict(R, kind='pubic_hair', regions=['pubic'], size='small', note='bikini pubic hair, grey'), 1)
add('UnderarmGreyMore', F, 'underarm_hair', ('grey',), 2048, dict(R, kind='body_hair', regions=[], size='tiny', note='unshaved underarms, grey'), 1)
add('TrailFemaleGrey', F, 'skin.female_trail', ('grey',), 2048, dict(R, kind='body_hair', regions=[], size='tiny', note='a faint grey line of hair below the navel'), 1)
add('PubicTrimGrey', M, 'pubic_hair', ('trim', 2048, HAIR_RGB['grey']), 2048, dict(R, kind='pubic_hair', regions=['pubic'], size='small', note='trimmed pubic hair, grey'), 1)
add('ChestLightGrey', M, 'skin.chest_hair', ('light', 'grey'), 2048, dict(R, kind='body_hair', regions=['chest'], size='medium', note='light chest hair, grey'), 1)
add('LimbHairGrey', M, 'skin.limb_hair', ('grey', 0.7), 2048, dict(R, kind='body_hair', regions=[], size='medium', note='arm and leg hair, grey'), 1)

# ---- 2026-10-14: tattoos by contributing artists (credits: tools/paint/art/contrib/CREDITS.md). Each is placed as its
# approved preview was (tools/paint/artist_flat.py). fine = studio work: only for people who do not live rough (C-23).
# Appended last: earlier seeds stay put.
VEX = dict(kind='tattoo', size='small', style=['military', 'pinup'], emblem=None, lore='fits', adult=False, quality='ok',
           fine=True)
# First added as a new template; Vex meant it to REPLACE the women's flash anchor, which it now does in place (below).
# Never released, so retired: its row stays only so the rows after it keep their seeds.
add('VexAnchorRedHeart', F, 'artist', ('vex_anchor_red_heart.png', 'forearm', 1, 'palm', 8.0, 2.0), 4096,
    dict(VEX, regions=['arm_r'], note='anchor with a red heart, inner wrist (by Vex)', retired=True), 1)
# Outer thighs, 10 cm, centred between the crotch and the knee (the thigh spot sits 1.8 cm / 2.6 cm low on the women's
# and men's bodies, measured 10-14). Separate left and right options, both sexes.
for side, label in ((-1, 'Left'), (1, 'Right')):
    for sexes, shift in ((F, 1.8), (M, 2.6)):
        add(f'VexAnchorThigh{label}', sexes, 'artist', ('vex_anchor_red_heart.png', 'thigh', side, 'outer', 10.0, None, shift),
            4096, dict(VEX, regions=['leg_l' if side < 0 else 'leg_r'],
                       note=f'anchor with a red heart, {label.lower()} outer thigh (by Vex)'), 1)
# 2026-10-17: Vex's heavy grey back hair, the one NEW template among his per-overlay reworks (painted by
# reworks.PIECES, below); tagged as the light grey one. Appended last: earlier seeds stay put.
add('BackHairGreyHeavy', M, 'skin.back_hair', ('grey', 1.0), 2048, dict(R, kind='body_hair', regions=['back'], size='large', note='back hair, grey'), 1)
# 2026-11-13 (alasdairn): synthetic skin. A first, painted design was rejected and never shipped: its rows stay,
# retired, only so the rows after them keep their seeds (appended last: earlier seeds stay put).
add('SynthSkin', BOTH, 'synth_skin', (), 4096, dict(R, kind='skin', regions=['full_body'], size='full', lore='breaks',
                                                    note='synthetic skin', retired=True), 1)
# What he settled on (test v3): his atlas's seam lines, crisp and dark, over the person's own skin with no shading, and
# a synth's joint lines on the hands (tools/paint/synthskin.py pack_body / pack_hands), worn with the face tints of
# tools/paint/make_faces.py. Selectable only: lore "breaks" keeps it out of every composer and Complexion's
# window, so it is only ever put on in LooksMenu's own lists. The male one fits Ace Male Race (the vanilla male body).
add('SynthShell', BOTH, 'pack_body', (), 4096, dict(R, kind='skin', regions=['full_body'], size='full', lore='breaks',
                                                note='synthetic shell'), 1)
add('SynthShellHands', BOTH, 'pack_hands', (), 2048, dict(R, kind='skin', regions=['hand_l', 'hand_r'], size='large',
                                                           lore='breaks', note='synthetic shell, hands'), 1)
# alasdairn after test v2: his material back on, the lines darkened over it, "as a secondary option": Plated
# (synthskin.plated_body / plated_hands), a lit overlay. Appended last: earlier seeds stay put.
add('SynthPlated', BOTH, 'plated_body', (), 4096, dict(R, kind='skin', regions=['full_body'], size='full', lore='breaks',
                                                   note='synthetic skin, plated'), 1)
add('SynthPlatedHands', BOTH, 'plated_hands', (), 2048, dict(R, kind='skin', regions=['hand_l', 'hand_r'], size='large',
                                                             lore='breaks', note='synthetic skin, plated hands'), 1)
# alasdairn 11-14 ("All three, see if you can make a male version too"): three looks from Synth Looksmenu Skin
# Override (Nexus 55413, patrox5; its textures by Aaron4412, Nexus 35269), tools/paint/synth55413.py: Panels (its
# plating, lit), Panel Lines (its lines only, multiplied) and Glow Lines in its three colours (unlit). The women's
# are its own textures; the men's carried over from them. Appended last: earlier seeds stay put.
add('SynthPanels', BOTH, 'panels_body', (), 4096, dict(R, kind='skin', regions=['full_body'], size='full', lore='breaks',
                                                   note='synthetic skin, panels'), 1)
add('SynthPanelsHands', BOTH, 'panels_hands', (), 2048, dict(R, kind='skin', regions=['hand_l', 'hand_r'], size='large',
                                                             lore='breaks', note='synthetic skin, panels, hands'), 1)
add('SynthPanelLines', BOTH, 'panel_lines_body', (), 4096, dict(R, kind='skin', regions=['full_body'], size='full',
                                                             lore='breaks', note='synthetic skin, panel lines'), 1)
add('SynthPanelLinesHands', BOTH, 'panel_lines_hands', (), 2048, dict(R, kind='skin', regions=['hand_l', 'hand_r'],
                                                                   size='large', lore='breaks',
                                                                   note='synthetic skin, panel lines, hands'), 1)
for _c in ('Blue', 'Pink', 'Green'):
    add(f'SynthGlow{_c}', BOTH, 'glow_body', (_c.lower(),), 2048, dict(R, kind='skin', regions=['full_body'], size='full',
                                                                       lore='breaks', note=f'synthetic skin, {_c.lower()} glow lines'), 1)
    add(f'SynthGlow{_c}Hands', BOTH, 'glow_hands', (_c.lower(),), 1024, dict(R, kind='skin', regions=['hand_l', 'hand_r'],
                                                                             size='large', lore='breaks',
                                                                             note=f'synthetic skin, {_c.lower()} glow lines, hands'), 1)


def replace_row(tid, painter, args, size, tag):
    """A template drawn anew in place: same id, same row (so the same seed), so the NPCs who already wear it show the
    new one rather than losing it."""
    i = next(k for k, r in enumerate(MARKS) if r[0] == tid)
    MARKS[i] = (tid, MARKS[i][1], painter, args, size, tag)


# Vex (10-14): his red-heart anchor REPLACES the women's flash anchor (inner right wrist, 8 cm, 2 cm above the wrist).
replace_row('Complexion_FlashAnchor_F01', 'artist', ('vex_anchor_red_heart.png', 'forearm', 1, 'palm', 8.0, 2.0), 4096,
            dict(VEX, regions=['arm_r'], note='flash: anchor with a red heart (by Vex)'))

# Vex (11-19, his own AI workflow): old cigarette burns and dog bites redrawn, placed as their approved previews were
# (build/vex/cig, build/vex/bite). The men's are 10% larger than the women's (Vex's rule, 11-19). Same ids and rows,
# tags unchanged, so the NPCs who wear them keep them and the composers pick exactly as before.
for _tid, _args in (
        ('Complexion_CigBurnsHealed_F01', ('vex_cigburns_healed_f.png', 'chest', 1, '', 3.5, None)),
        ('Complexion_CigBurnsHealed_M01', ('vex_cigburns_healed_m.png', 'chest', 1, '', 3.85, None)),
        ('Complexion_BiteScarDog_F01', ('vex_dogbite_f01.png', 'thigh', 1, 'front', 5.0, None)),
        ('Complexion_BiteScarDog_F02', ('vex_dogbite_f02.png', 'forearm', -1, 'front', 3.5, None)),
        ('Complexion_BiteScarDog_M01', ('vex_dogbite_m01.png', 'upper_arm', -1, 'front', 5.5, None)),
        ('Complexion_BiteScarDog_M02', ('vex_dogbite_m02.png', 'forearm', -1, 'front', 3.85, None)),
        # human bites on the RIGHT, so one person's dog and human bites never land on each other
        ('Complexion_BiteScarHuman_F01', ('vex_humanbite_f01.png', 'forearm', 1, 'front', 3.5, None)),
        ('Complexion_BiteScarHuman_M01', ('vex_humanbite_m01.png', 'upper_arm', 1, 'outer', 3.85, None, 5.0)),
        # Vex (11-26, v4): bullet-scar clusters on the main spot of the old painted ones (scars of 1 px = 0.03 cm,
        # the men's 0.033); args after from_end: shift up, across outwards (cm)
        ('Complexion_BulletScars_F01', ('vex_bulletscars_f01.png', 'chest', 1, '', 6.66, None, -2.6, 4.9)),
        ('Complexion_BulletScars_F02', ('vex_bulletscars_f02.png', 'belly', 0, '', 4.98, None, 1.4)),
        ('Complexion_BulletScars_M01', ('vex_bulletscars_m01.png', 'chest', -1, '', 7.39, None, -0.2, 4.5)),
        ('Complexion_BulletScars_M02', ('vex_bulletscars_m02.png', 'upper_back', 0, '', 5.68, None, 8.6)),
        # Vex (11-26, v3): fresh cigarette burns on the old ones' spots, each burn ~1.1 cm (1 px = 0.0053 cm, men 0.0058)
        ('Complexion_CigBurns_F01', ('vex_cigburns_fresh_f01.png', 'thigh', 1, 'front', 3.88, None, -0.33)),
        ('Complexion_CigBurns_F02', ('vex_cigburns_fresh_f02.png', 'thigh', -1, 'front', 3.83, None, 2.15)),
        ('Complexion_CigBurns_M01', ('vex_cigburns_fresh_m01.png', 'forearm', -1, 'front', 4.1, None, 1.22)),
        ('Complexion_CigBurns_M02', ('vex_cigburns_fresh_m02.png', 'thigh', -1, 'front', 4.14, None, 1.26))):
    _row = next(r for r in MARKS if r[0] == _tid)
    replace_row(_tid, 'artist', _args, _row[4], _row[5])

# Names shown in LooksMenu's list and Complexion's window ("Complexion - <name>"), where the artist gave one; every other
# template shows its note. Display only: saves keep the id, and the tags (so the composers) never see these.
# Vex's format (10-14): "(Location)(Sex) Design".
NAMES = {
    'Complexion_FlashAnchor_F01': '(Right Wrist)(Female) Anchor&Heart',
    'Complexion_VexAnchorThighLeft_F01': '(Left Thigh)(Female) Anchor&Heart',
    'Complexion_VexAnchorThighLeft_M01': '(Left Thigh)(Male) Anchor&Heart',
    'Complexion_VexAnchorThighRight_F01': '(Right Thigh)(Female) Anchor&Heart',
    'Complexion_VexAnchorThighRight_M01': '(Right Thigh)(Male) Anchor&Heart',
    'Complexion_CigBurnsHealed_F01': '(Chest)(Female) Old Cig Burn',
    'Complexion_CigBurnsHealed_M01': '(Chest)(Male) Old Cig Burn',
    'Complexion_BiteScarDog_F01': '(Right Thigh)(Female) Dog Bite',
    'Complexion_BiteScarDog_F02': '(Left Forearm)(Female) Dog Bite',
    'Complexion_BiteScarDog_M01': '(Left Shoulder)(Male) Dog Bite',
    'Complexion_BiteScarDog_M02': '(Left Forearm)(Male) Dog Bite',
    'Complexion_BiteScarHuman_F01': '(Right Forearm)(Female) Human Bite',
    'Complexion_BiteScarHuman_M01': '(Right Shoulder)(Male) Human Bite',
    'Complexion_BulletScars_F01': '(Right Chest)(Female) Bullet Scars',
    'Complexion_BulletScars_F02': '(Belly)(Female) Bullet Scars',
    'Complexion_BulletScars_M01': '(Left Chest)(Male) Bullet Scars',
    'Complexion_BulletScars_M02': '(Upper Back)(Male) Bullet Scars',
    'Complexion_CigBurns_F01': '(Right Thigh)(Female) Fresh Cig Burn',
    'Complexion_CigBurns_F02': '(Left Thigh)(Female) Fresh Cig Burn',
    'Complexion_CigBurns_M01': '(Left Forearm)(Male) Fresh Cig Burn',
    'Complexion_CigBurns_M02': '(Left Thigh)(Male) Fresh Cig Burn',
    # each says which body it is for: in LooksMenu's Add list the female and male ones otherwise read the same
    'Complexion_SynthShell_F01': '(Body)(Female) Synthetic Skin - Seams',
    'Complexion_SynthShell_M01': '(Body)(Male) Synthetic Skin - Seams',
    'Complexion_SynthShellHands_F01': '(Hands)(Female) Synthetic Skin - Seams',
    'Complexion_SynthShellHands_M01': '(Hands)(Male) Synthetic Skin - Seams',
    'Complexion_SynthPlated_F01': '(Body)(Female) Synthetic Skin - Plated',
    'Complexion_SynthPlated_M01': '(Body)(Male) Synthetic Skin - Plated',
    'Complexion_SynthPlatedHands_F01': '(Hands)(Female) Synthetic Skin - Plated',
    'Complexion_SynthPlatedHands_M01': '(Hands)(Male) Synthetic Skin - Plated',
    'Complexion_SynthPanels_F01': '(Body)(Female) Synthetic Skin - Panels',
    'Complexion_SynthPanels_M01': '(Body)(Male) Synthetic Skin - Panels',
    'Complexion_SynthPanelsHands_F01': '(Hands)(Female) Synthetic Skin - Panels',
    'Complexion_SynthPanelsHands_M01': '(Hands)(Male) Synthetic Skin - Panels',
    'Complexion_SynthPanelLines_F01': '(Body)(Female) Synthetic Skin - Panel Lines',
    'Complexion_SynthPanelLines_M01': '(Body)(Male) Synthetic Skin - Panel Lines',
    'Complexion_SynthPanelLinesHands_F01': '(Hands)(Female) Synthetic Skin - Panel Lines',
    'Complexion_SynthPanelLinesHands_M01': '(Hands)(Male) Synthetic Skin - Panel Lines',
    'Complexion_SynthGlowBlue_F01': '(Body)(Female) Synthetic Skin - Glow Lines Blue',
    'Complexion_SynthGlowBlue_M01': '(Body)(Male) Synthetic Skin - Glow Lines Blue',
    'Complexion_SynthGlowBlueHands_F01': '(Hands)(Female) Synthetic Skin - Glow Lines Blue',
    'Complexion_SynthGlowBlueHands_M01': '(Hands)(Male) Synthetic Skin - Glow Lines Blue',
    'Complexion_SynthGlowPink_F01': '(Body)(Female) Synthetic Skin - Glow Lines Pink',
    'Complexion_SynthGlowPink_M01': '(Body)(Male) Synthetic Skin - Glow Lines Pink',
    'Complexion_SynthGlowPinkHands_F01': '(Hands)(Female) Synthetic Skin - Glow Lines Pink',
    'Complexion_SynthGlowPinkHands_M01': '(Hands)(Male) Synthetic Skin - Glow Lines Pink',
    'Complexion_SynthGlowGreen_F01': '(Body)(Female) Synthetic Skin - Glow Lines Green',
    'Complexion_SynthGlowGreen_M01': '(Body)(Male) Synthetic Skin - Glow Lines Green',
    'Complexion_SynthGlowGreenHands_F01': '(Hands)(Female) Synthetic Skin - Glow Lines Green',
    'Complexion_SynthGlowGreenHands_M01': '(Hands)(Male) Synthetic Skin - Glow Lines Green',
}


def _vex_list():
    """Vex's edit of every tattoo's name (10-15, art/contrib/vex_names.csv): a name in his format; a blank name =
    REMOVED (kept installed so saved looks still find it, but not playable and untagged, so neither LooksMenu's list,
    Complexion's window nor the composers offer it); a note = a rework (tools/paint/reworks.py), whose new name
    waits until its redrawn piece is in the build, so a name never describes a place the texture is not.
    A "per-overlay request" row is written only once Vex has OKed that piece's render (and alasdairn cleared his
    confirmed changes to ship, 10-17): those are REWORKED -- painted by reworks.PIECES / faded by reworks.FADES -- and
    take their new name."""
    import csv
    names, removed, reworked = {}, set(), set()
    with open(HERE / 'art' / 'contrib' / 'vex_names.csv', encoding='utf-8-sig', newline='') as f:
        rows = csv.reader(f)
        next(rows)
        for tid, _, name, *note in rows:
            note = (note[0] if note else '').strip()
            if not name.strip():
                removed.add(tid)
            elif not note or note.startswith('going to be replaced'):
                names[tid] = name.strip()
            elif note.startswith('per-overlay request'):
                names[tid] = name.strip()
                reworked.add(tid)
    return names, removed, reworked


VEX_NAMES, REMOVED, REWORKED = _vex_list()
NAMES = {**VEX_NAMES, **NAMES}


def design(spec, rng):
    kind, *rest = spec
    if kind == 'vault':
        return decals.vault_number(rest[0])
    if kind in ('card', 'dice', 'lucky', 'dollar'):
        return getattr(decals, kind)()
    if kind == 'band':
        return decals.band(rng, kind=rest[0])
    if kind in ('barbed', 'chain', 'garter', 'sleeve'):
        return getattr(decals, kind)(rng)
    if kind == 'word':
        text, font, arc = rest
        return decals.word(text, font, arc)
    if kind == 'emblem':
        return decals.emblem(rest[0])
    if kind == 'arrow':
        text, font, direction = rest
        return decals.arrow_word(text, font, direction)
    if kind == 'tally':
        return decals.tally(rest[0])
    if kind == 'tribal' and rest:
        return decals.tribal(np.random.default_rng(rest[0]))  # a design replayed from another template's seed
    return {'mandala': decals.mandala, 'tribal': decals.tribal, 'barcode': decals.barcode}.get(kind, None)(rng) \
        if kind != 'dots' else decals.prison_dots()


def paint(painter, m, rng, args):
    if painter == 'decal':
        spec, spot, side, width, ink, crude = args
        return decals.project(m, design(spec, rng), spot, side, width=width, ink=ink, crude=crude, seed=int(rng.integers(1 << 30)))
    if painter == 'wrap':
        spec, where, side, height, ink, crude = args
        return decals.wrap(m, design(spec, rng), where, side, height=height, ink=ink, crude=crude, seed=int(rng.integers(1 << 30)))
    if painter == 'flash':
        motif, margs, spot, side, width, faded, crude = args
        return flash.project_rgba(m, flash.MOTIFS[motif](*margs), spot, side, width=width, faded=faded, crude=crude,
                                  rotate=float(rng.uniform(-0.15, 0.15)), seed=int(rng.integers(1 << 30)))
    if painter == 'scar_decal':
        spec, spot, side, width = args
        return life.scar_decal(m, rng, design(spec, rng), spot, side, width)
    if painter == 'artist':   # a contributed design (tools/paint/art/contrib, CREDITS.md), placed as its preview was
        import artist_flat
        file, place, side, face, height_cm, from_end_cm, *rest = args
        return artist_flat.place_design(m, HERE / 'art' / 'contrib' / file, place, side, face, height_cm,
                                        from_end_cm=from_end_cm, shift_cm=rest[0] if rest else 0.0,
                                        across_cm=rest[1] if len(rest) > 1 else 0.0)
    if painter.startswith('skin.'):
        return getattr(skin, painter[5:])(m, rng, *args)
    for module in (real, marks, realism, life, hands, synthskin, synth55413):   # real first: its painters replace the old ones (10-09)
        if hasattr(module, painter):
            return getattr(module, painter)(m, rng, *args)
    raise SystemExit(f'no painter {painter}')


def dilate(rgb, alpha, covered, steps=6):
    """Spreads colour (not opacity) a few texels past the UV islands, so filtering at a seam does not pull in
    black. Alpha outside the islands stays 0."""
    rgb = rgb.copy()
    have = covered.copy()
    for _ in range(steps):
        grown = have.copy()
        acc = np.zeros_like(rgb)
        cnt = np.zeros(have.shape)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            sh = np.roll(have, (dy, dx), (0, 1))
            acc += np.roll(rgb, (dy, dx), (0, 1)) * sh[..., None]
            cnt += sh
        new = (~have) & (cnt > 0)
        rgb[new] = acc[new] / cnt[new][:, None]
        grown |= new
        have = grown
    return rgb


SKIN = np.array((0.80, 0.64, 0.54))  # the skin the painters (and preview.py) paint over


def multiplier(rgb, alpha):
    """What the multiply material needs: per texel, the factor the skin is multiplied by -- 1 where nothing is
    painted, colour/skin where the mark is opaque -- stored as factor x NEUTRAL (the material scales it back).
    Everywhere off the marks, and off the UV islands, it is exactly NEUTRAL: no seam, no tint."""
    factor = 1.0 + alpha[..., None] * (rgb / SKIN - 1.0)
    tex = np.clip(factor * NEUTRAL, 0.0, 1.0)
    return Image.fromarray((tex * 255 + 0.5).astype(np.uint8), 'RGB')


def bleed(img, covered, steps=16):
    """Spreads the finished multiplier past the UV islands' edges: every texel off the islands, out to `steps`
    texels, takes the mean of its already-filled neighbours. Without it the off-island texels are neutral, and
    filtering and mipmaps blend that neutral into a dark mark wherever it meets an island's edge -- a pale line
    through the pubic hair, in game 2026-10-03. Only off-island texels change, recomputed from the islands each
    time, so running it twice gives the same texture."""
    tex = np.asarray(img, dtype=np.float64).copy()
    have = covered.copy()
    for _ in range(steps):
        acc = np.zeros_like(tex)
        cnt = np.zeros(have.shape)
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            sh = np.roll(have, (dy, dx), (0, 1))
            acc += np.roll(tex, (dy, dx), (0, 1)) * sh[..., None]
            cnt += sh
        new = (~have) & (cnt > 0)
        tex[new] = acc[new] / cnt[new][:, None]
        have = have | new
    return Image.fromarray(np.clip(tex + 0.5, 0, 255).astype(np.uint8), 'RGB')


def encode(tool, png, tex_dir, tid):
    """The PNG to BC7 with mipmaps, named as the material names it (BC7: see BASE_COLOUR)."""
    r = subprocess.run([str(tool), '-nologo', '-y', '-ft', 'dds', '-f', 'BC7_UNORM', '-bcmax', '-m', '0', '-o', str(tex_dir), str(png)],
                       capture_output=True, text=True)
    made = next((f for f in tex_dir.iterdir() if f.name.lower() == f'{tid}_d.dds'.lower()), None)
    if r.returncode or not made:
        sys.exit(f'texconv failed on {png}: {r.stdout[-300:]} {r.stderr[-300:]}')
    if made.name != f'{tid}_d.dds':
        made.rename(tex_dir / f'{tid}_d.dds')  # texconv writes .DDS; the material names .dds


def texconv():
    for t in TEXCONV:
        if t.exists():
            return t
    found = shutil.which('texconv')
    if found:
        return pathlib.Path(found)
    sys.exit('texconv not found')


def bgem(diffuse, normal):
    def s(path):
        raw = path.encode('ascii') + b'\0'
        return struct.pack('<I', len(raw)) + raw
    return BGEM_HEAD + s(diffuse) + BGEM_MID + s(normal) + BGEM_TAIL


# The plated variant's material: byte for byte the layout of a BGSM overlay the game already draws (LMNSOverlays' nail
# polish, cbbe_fnails_1.bgsm, read 11-13: version 2, alpha blend 6/7 with alpha test at 128, z write and test, SSR),
# with three changes in its tail: no rim lighting and no subsurface (a synthetic surface, not skin), white specular.
BGSM_HEAD = bytes.fromhex(
    '4247534d020000000300000000000000000000000000803f0000803f0000803f01060000000700000080010101010000000000000000'
    '000000000000803f00')
BGSM_TAIL = bytearray.fromhex(
    '0001cdcccc3dcdcc4c3d01cdcc8c3f010000803fd4d2523febe9693f0000803f0000803f0000a040000080bf000080bf000080bf00'
    '0080bf000080bf000080bf1f00000074656d706c6174652f536b696e54656d706c6174655f5765742e6267736d0000000000803f00'
    '00000100010000000000008180003f8180003f8180003f0000010000000000000000000000000000000000000000007380003f00')
BGSM_TAIL[1] = 0                                     # rim lighting off
BGSM_TAIL[10] = 0                                    # subsurface lighting off
BGSM_TAIL[16:28] = struct.pack('<3f', 1.0, 1.0, 1.0)  # specular colour white (the polish's was pink)
BGSM_TAIL = bytes(BGSM_TAIL)
assert len(BGSM_HEAD) == 63 and len(BGSM_TAIL) == 304 - 146


def bgsm(diffuse, specular, normal=''):
    """Textures, in BGSM v2's order: diffuse, normal (none: the mesh's own), smooth/spec, then six unused."""
    def s(path):
        raw = path.encode('ascii') + b'\0'
        return struct.pack('<I', len(raw)) + raw
    return BGSM_HEAD + s(diffuse) + s(normal) + s(specular) + s('') * 6 + BGSM_TAIL


# The glow material: the multiply BGEM's layout with INVB's alpha blending (SRC_ALPHA / INV_SRC_ALPHA) back -- unlit,
# so its colours glow -- and its colour as painted (base colour 1, scale 1: the multiply's x2 would wash it out).
GLOW_HEAD = BGEM_HEAD.replace(bytes.fromhex('01040000000100000000'), bytes.fromhex('01060000000700000000'), 1)
assert GLOW_HEAD != BGEM_HEAD and len(GLOW_HEAD) == len(BGEM_HEAD)
GLOW_TAIL = bytes.fromhex(
    '0100000000' '000000000000' + struct.pack('<fff', 1.0, 1.0, 1.0).hex() + struct.pack('<f', 1.0).hex() +
    '00000000000000000000000000000000' '00000000' '00' '00000000')
assert len(GLOW_TAIL) == len(BGEM_TAIL)


# Men's lit HANDS overlays (Plated, Panels) are the same .bgsm as everyone's. LooksMenu clones the hands WITH their
# own shader and lays the .bgsm over it, so it needs hands whose shader is the skin-tint one (type 5: vanilla
# MaleHands.nif, the women's hands, every body). BodyTalk's MaleHands.nif carries a Default (type 0) shader with vertex
# colours: on it no lit overlay works (never drew, or blinked off every few seconds; an effect .bgem stayed but never
# matched the body). With vanilla hands the same .bgsm draws steadily and the wrist is seamless (Fo4-mcp v13, 11-14).
# The fix for BodyTalk users is a skin-tint male hands mesh (Anatomy-specialist), not a material here.


def glow_bgem(diffuse, normal):
    def s(path):
        raw = path.encode('ascii') + b'\0'
        return struct.pack('<I', len(raw)) + raw
    return GLOW_HEAD + s(diffuse) + BGEM_MID + s(normal) + GLOW_TAIL


def encode_normal(tool, src, tex_dir, tid, size):
    """A normal map (the 55413 pack's, 4096 BC5 for body and hands alike) re-encoded at the overlay's own size as
    <tid>_n.dds, BC5 as it came."""
    tmp = tex_dir / f'{tid}_n.dds'
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        # two steps: texconv cannot resize a block-compressed map and rebuild its mips at once ("FAILED [mipmaps]")
        flat = pathlib.Path(td) / 'flat'
        flat.mkdir()
        r = subprocess.run([str(tool), '-nologo', '-y', '-ft', 'dds', '-f', 'R8G8B8A8_UNORM', '-w', str(size), '-h', str(size),
                            '-m', '1', '-o', str(flat), str(src)], capture_output=True, text=True)
        staged = next(flat.iterdir(), None)
        if r.returncode or not staged:
            sys.exit(f'texconv failed on {src}: {r.stdout[-300:]} {r.stderr[-300:]}')
        staged = staged.rename(flat / f'{tid}_n.dds')
        r = subprocess.run([str(tool), '-nologo', '-y', '-ft', 'dds', '-f', 'BC5_UNORM', '-m', '0', '-o', str(tex_dir),
                            str(staged)], capture_output=True, text=True)
    made = next((f for f in tex_dir.iterdir() if f.name.lower() == tmp.name.lower()), None)
    if r.returncode or not made:
        sys.exit(f'texconv failed on {src}: {r.stdout[-300:]} {r.stderr[-300:]}')
    if made.name != tmp.name:
        made.rename(tmp)


def paint_glow(painter, m, rng, args, png, tex_dir, tid, tool):
    """A glow overlay: its colour bled past the UV islands, its opacity as painted, to BC7."""
    D = paint(painter, m, rng, args)
    rgb = bleed(Image.fromarray((np.clip(D[..., :3], 0, 1) * 255 + 0.5).astype(np.uint8), 'RGB'), m.covered)
    a = Image.fromarray((np.clip(D[..., 3], 0, 1) * 255 + 0.5).astype(np.uint8), 'L')
    Image.merge('RGBA', (*rgb.split(), a)).save(png)
    encode(tool, png, tex_dir, tid)
    return float((D[..., 3] > 0.5).mean())


def paint_lit(painter, m, rng, args, png, tex_dir, tid, tool):
    """A lit overlay: its diffuse (RGBA, colour bled past the UV islands) to BC7 and its smooth/spec map (specular,
    smoothness; half size) to BC5, beside the material."""
    diffuse, spec = paint(painter, m, rng, args)
    cov = m.covered
    rgb = bleed(Image.fromarray((np.clip(diffuse[..., :3], 0, 1) * 255 + 0.5).astype(np.uint8), 'RGB'), cov)
    a = Image.fromarray((np.clip(diffuse[..., 3], 0, 1) * 255 + 0.5).astype(np.uint8), 'L')
    Image.merge('RGBA', (*rgb.split(), a)).save(png)
    encode(tool, png, tex_dir, tid)
    sp = np.zeros(spec.shape[:2] + (3,))
    sp[..., :2] = spec
    spimg = bleed(Image.fromarray((np.clip(sp, 0, 1) * 255 + 0.5).astype(np.uint8), 'RGB'), cov)
    spng = png.with_name(f'{tid}_s.png')
    spimg.resize((spimg.width // 2, spimg.height // 2), Image.LANCZOS).save(spng)
    r = subprocess.run([str(tool), '-nologo', '-y', '-ft', 'dds', '-f', 'BC5_UNORM', '-m', '0', '-o', str(tex_dir), str(spng)],
                       capture_output=True, text=True)
    made = next((f for f in tex_dir.iterdir() if f.name.lower() == f'{tid}_s.dds'.lower()), None)
    if r.returncode or not made:
        sys.exit(f'texconv failed on {spng}: {r.stdout[-300:]} {r.stderr[-300:]}')
    if made.name != f'{tid}_s.dds':
        made.rename(tex_dir / f'{tid}_s.dds')
    return float((diffuse[..., 3] > 0.5).mean())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', type=pathlib.Path, default=DATA)
    ap.add_argument('--only', default='', help='paint only templates starting with one of these (comma-separated)')
    ap.add_argument('--missing', action='store_true', help='paint only templates with no texture yet')
    ap.add_argument('--shard', default='', help='k/N: paint only every Nth template from the k-th (run N at once)')
    ap.add_argument('--rebleed', action='store_true', help='apply bleed() to the finished PNGs and re-encode (no repaint)')
    a = ap.parse_args()
    tex_dir = ROOT / 'data' / 'Textures' / 'Overlays' / 'Complexion'
    mat_dir = ROOT / 'data' / 'Materials' / 'Overlays' / 'Complexion'
    json_dir = ROOT / 'data' / 'F4SE' / 'Plugins' / 'F4EE' / 'Overlays' / 'Complexion.esp'
    work = ROOT / 'build' / 'marks'
    for d in (tex_dir, mat_dir, json_dir, work):
        d.mkdir(parents=True, exist_ok=True)
    tool = texconv()
    maps = {}
    if a.rebleed:
        for tid, sex, painter, args, size, tag in MARKS:
            if tag.get('retired') or painter in LIT_PAINTERS or painter in GLOW_PAINTERS:   # bled as they are painted
                continue
            png = work / f'{tid}_d.png'
            if a.only and not tid.startswith(tuple(a.only.split(','))):
                continue
            if not png.exists():
                print(f'  {tid}: no PNG, repaint it')
                continue
            on_hands = painter in HAND_PAINTERS
            img = Image.open(png).convert('RGB')
            key = (sex, img.size[0], on_hands)
            if key not in maps:
                maps[key] = hands.HandMap(a.data, sex, img.size[0]) if on_hands else UVMap(a.data, sex, img.size[0])
            bleed(img, maps[key].covered).save(png)
            encode(tool, png, tex_dir, tid)
        print('re-bled')
        return
    entries, tags = [], {}
    for n, (tid, sex, painter, args, size, tag) in enumerate(MARKS):
        if tag.get('retired'):
            continue  # not shipped, not tagged, not painted -- n still counts it, so seeds stay put
        female = sex == 'female'
        on_hands = painter in HAND_PAINTERS
        # The body is LooksMenu slot 3, the hands slot 4 (as the packs' nails, LMNSOverlays f_nails_1).
        entries.append({'id': tid, 'name': f'Complexion - {NAMES.get(tid, tag["note"])}',
                        'slots': [{'slot': 4 if on_hands else 3, 'material': f'overlays\\Complexion\\{tid}.{"bgsm" if painter in LIT_PAINTERS else "bgem"}'}],
                        'playable': tid not in REMOVED, 'transformable': not on_hands, 'sort': 0, 'gender': 1 if female else 0})
        if tag['kind'] in hair.HAIR_KINDS:
            tag = dict(tag, hair=hair.family(painter, args))  # one colour per person: the composer matches it
        tag = dict(tag, **traits.of(tag))  # nasty / age / tones (tools/paint/traits.py)
        if tid not in REMOVED:  # a removed one is still painted and installed (saved looks keep it), never offered
            tags[('f:' if female else 'm:') + tid] = tag
        if a.only and not tid.startswith(tuple(a.only.split(','))):
            continue
        if a.shard and n % int(a.shard.split('/')[1]) != int(a.shard.split('/')[0]):
            continue
        if a.missing and (tex_dir / f'{tid}_d.dds').exists():
            continue
        piece = None
        if tid in REWORKED:
            import reworks   # here, not at the top: reworks imports this module
            piece = reworks.PIECES.get(tid)
            if piece:
                size = piece['size']
        key = (sex, size, on_hands)
        if key not in maps:
            maps[key] = hands.HandMap(a.data, sex, size) if on_hands else UVMap(a.data, sex, size)
        m = maps[key]
        if painter in GLOW_PAINTERS:
            png = work / f'{tid}_d.png'
            share = paint_glow(painter, m, np.random.default_rng(1000 + n), args, png, tex_dir, tid, tool)
            (mat_dir / f'{tid}.bgem').write_bytes(glow_bgem(f'overlays/Complexion/{tid}_d.dds', (hands.NORMAL if on_hands else NORMAL)[sex]))
            print(f'  {tid}: {painter}{args} (glow) {size}px, {share * 100:.1f}% of the map')
            continue
        if painter in LIT_PAINTERS:
            png = work / f'{tid}_d.png'
            share = paint_lit(painter, m, np.random.default_rng(1000 + n), args, png, tex_dir, tid, tool)
            # never empty: in game (v6, 11-14) a lit HANDS overlay with no normal map did not draw at all (Plated's and
            # the men's Panels hands), and the men's Panels body drew its black lines brown and bleeding; the women's
            # Panels, which had the pack's normal map, were right. So the game's own body or hands normal map.
            normal = (hands.NORMAL if on_hands else NORMAL)[sex]
            if painter.startswith('panels_') and not on_hands:   # bevels from its own (retraced) lines, both sexes:
                # the pack's normal map bevels its old wide hand-drawn lines, off the retraced ones (11-14). Hands keep
                # the game's hands normal: what was proven seamless at the wrist (Fo4-mcp v13 11-14)
                normal = f'overlays/Complexion/{tid}_n.dds'
                rgb = np.asarray(Image.open(png).convert('RGB'), np.float32) / 255
                npng = png.with_name(f'{tid}_n.png')
                Image.fromarray((synth55413.bevel_normal(rgb) * 255 + 0.5).astype(np.uint8), 'RGB').save(npng)
                encode_normal(tool, npng, tex_dir, tid, size)
            else:
                (tex_dir / f'{tid}_n.dds').unlink(missing_ok=True)   # the women's Panels hands had the pack's (to 11-14)
            (mat_dir / f'{tid}.bgsm').write_bytes(bgsm(f'overlays/Complexion/{tid}_d.dds', f'overlays/Complexion/{tid}_s.dds', normal))
            (mat_dir / f'{tid}.bgem').unlink(missing_ok=True)   # the men's hands' effect stand-in (v7-v11)
            print(f'  {tid}: {painter} (lit) {size}px, {share * 100:.1f}% of the map')
            continue
        if piece:   # Vex's confirmed rework, finished exactly as its approved render was (reworks.render, artist_art.save)
            rgb, alpha = piece['fn'](m)
            if not piece['hands']:
                alpha = alpha * seams.seam_fade(m, *seams.TATTOO_FADE)
        else:
            rng = np.random.default_rng(1000 + n)
            rgb, alpha = paint(painter, m, rng, args)
            if not on_hands and painter not in SEAM_EXEMPT:
                # no hard line against the head or hands (owner, 10-03); an artist's piece only at its very edge
                alpha = alpha * (seams.seam_fade(m, *seams.TATTOO_FADE) if painter == 'artist' else seams.seam_fade(m))
        rgb = dilate(rgb, alpha, m.covered)
        img = bleed(multiplier(rgb, alpha), m.covered)
        png = work / f'{tid}_d.png'
        img.save(png)
        if tid in REWORKED and tid in reworks.FADES:   # Vex 10-17: the finished texture pulled toward neutral
            reworks.fade_texture(png, reworks.FADES[tid]).save(png)
        encode(tool, png, tex_dir, tid)
        (mat_dir / f'{tid}.bgem').write_bytes(bgem(f'overlays/Complexion/{tid}_d.dds', (hands.NORMAL if on_hands else NORMAL)[sex]))
        print(f'  {tid}: {painter}{args} {size}px, {float((alpha > 0.05).mean()) * 100:.1f}% of the map')
        del rgb, alpha, img  # the full-res arrays: kept for a preview sheet they grew ~130 MB per template (every OOM, 10-03)
    (json_dir / 'overlays.json').write_text(json.dumps(entries, indent=1), encoding='utf-8', newline='\n')
    (ROOT / 'data' / 'tags' / 'complexion.json').write_text(json.dumps(tags, indent=1), encoding='utf-8', newline='\n')
    # Review sheets come from the finished textures: tools/paint/review.py (and review_hands.py).
    print(f'{len(entries)} templates; textures in {tex_dir}')


if __name__ == '__main__':
    main()
