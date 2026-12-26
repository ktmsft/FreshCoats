"""Builds the Fresh Coats zips from your own game's coat lists.

Run the extractor first (see README), then: python build.py
"""
import argparse
import json
import re
import shutil
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent
COATS = json.loads((ROOT / 'coats.json').read_text(encoding='utf-8'))
VERSION = COATS['version']
AUTHOR = 'bitofmoss'  # forking? put your name here
HORSE = 'a_c_horse_'

INSTALL_XML = '''<!-- Fresh Coats by bitofmoss. See LICENSE.txt -->
<EasyInstall>
    <Name>{name}</Name>
    <Author>{author}</Author>
    <Version>{version}</Version>
    <Link>https://www.nexusmods.com/reddeadredemption2/mods/12384</Link>
    <Metadata></Metadata>
    <Resources>
        <Resource>
            <StreamingFiles>stream</StreamingFiles>
        </Resource>
    </Resources>
</EasyInstall>
'''


# ---- READING COAT LISTS ----

def read_list(data, model):
    """One coat list, split into (text before, [coats], text after)."""
    path = data / f'{model}.xml'
    if not path.exists():
        raise SystemExit(f'Missing {path}. Run the extractor first.')
    text = path.read_text(encoding='utf-8-sig')
    # CodeX writes names it doesn't know as Abcdefg_0x12345678, the game wants 0x12345678
    text = re.sub(r'\b[A-Za-z0-9]+_(0x[0-9A-F]{8})\b', r'\1', text)
    odd = re.search(r'\w+_0x[0-9A-Fa-f]+', text)
    if odd:
        raise SystemExit(f'{path}: {odd.group()} is not a name the game knows')
    m = re.search(r'<outfits itemType="MetaPedOutfit">\n(.*?)\n *</outfits>', text, re.S)
    if not m:
        raise SystemExit(f'No coats found in {path}')
    coats = top_items(m.group(1))
    assert '\n'.join(coats) == m.group(1), f'{model}: coat list did not split cleanly'
    return text[:m.start(1)], coats, text[m.end(1):]


def top_items(text):
    """The outermost <Item> blocks, indentation included."""
    items, depth, start = [], 0, 0
    for tag in re.finditer(r'^ *<Item>|</Item>', text, re.M):
        if tag.group() != '</Item>':
            if depth == 0:
                start = tag.start()
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                items.append(text[start:tag.end()])
    return items


def coat_name(coat):
    m = re.search(r'<name>([^<]*)</name>', coat)
    return m.group(1) if m else ''


def look(coat):
    """A coat without its name, to spot Online coats that vanilla already has."""
    return re.sub(r'\s+', ' ', re.sub(r'<name>[^<]*</name>|<name ?/>', '', coat, count=1))


def parts_span(coat):
    """Where the coat's own body parts sit. Skinned and carcass versions don't count."""
    m = re.search(r'^   <explicitAssets(?: [^>]*[^/])?>\n(.*?)\n   </explicitAssets>', coat, re.M | re.S)
    return m.span(1) if m else None


def parts(coat):
    span = parts_span(coat)
    return top_items(coat[slice(*span)]) if span else []


# ---- CHANGING COATS ----

def no_preload(coat):
    """Rockstar only preloads the first few coats on a list, so added ones don't either."""
    return re.sub(r'(<(?:priorityLoad|preStream) value=")True(" />)', r'\1False\2', coat)


def fill(coat, others):
    """Some glowing eye looks are missing a body part. Borrow it from a normal Online coat."""
    def key(part):
        return re.sub(r'\s+', ' ', part.strip())

    own = {key(p) for p in parts(coat)}
    donors = [parts(o) for o in others if own < {key(p) for p in parts(o)}]
    if not own or not donors:
        raise SystemExit(f'{coat_name(coat)}: no Online coat to borrow the missing part from')
    donor = min(donors, key=len)  # fewest extras wins, first one if tied
    start, end = parts_span(coat)
    return coat[:start] + '\n'.join(donor) + coat[end:]


# ---- BUILDING ----

def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8', newline='\n')


def write_part(folder, name, lists):
    """One LML folder: install.xml plus its coat lists."""
    write(folder / 'install.xml', INSTALL_XML.format(name=escape(name), author=escape(AUTHOR), version=VERSION))
    for model, text in lists.items():
        write(folder / 'stream' / f'{model}.ymt', text)


def build_animal(data, animal, main_dir, specials_dir):
    folder, model = animal['folder'], animal['model']
    before, vanilla, after = read_list(data, model)
    online = read_list(data, animal['online'])[1]
    specials = animal.get('specials', [])
    not_normal = {s['name'] for s in specials} | set(animal.get('skip', []))
    seen = {look(c) for c in vanilla}
    fewest = min(len(parts(c)) for c in vanilla)
    if fewest == 0:
        raise SystemExit(f'{folder}: a vanilla coat has no body parts, so the crash check below would miss bad coats')

    # vanilla coats first so every number stays the same, Online after
    added = []
    for coat in online:
        if look(coat) in seen or coat_name(coat) in not_normal:
            continue
        if len(parts(coat)) < fewest and not animal.get('fewerPartsOk'):
            # fewer parts usually means a carcass or ghost, and one of those crashed the game
            print(f'  {folder}: left out {coat_name(coat)}, it has fewer parts than any vanilla coat')
            continue
        added.append(no_preload(coat))
    coats = vanilla + added
    if added:
        write_part(main_dir / folder, f'Fresh Coats - {folder}', {model: before + '\n'.join(coats) + after})

    # Specials: same list, weird ones on the end
    extra = []
    for s in specials:
        found = [c for c in online if coat_name(c) == s['name']]
        if len(found) != 1:
            raise SystemExit(f'{folder}: expected one {s["name"]} ({s["look"]}), found {len(found)}')
        coat = found[0]
        if s.get('fill'):
            coat = fill(coat, [c for c in online if c is not coat])
        extra.append(no_preload(coat))
    if extra:
        write_part(specials_dir / folder, f'Fresh Coats - Specials - {folder}',
                   {model: before + '\n'.join(coats + extra) + after})
    return dict(folder=folder, model=model, vanilla=len(vanilla), added=len(added), looks=[s['look'] for s in specials])


def build_horses(data, main_dir):
    """Online horse coats go on a similar vanilla horse, after its own coats."""
    lists, rows = {}, []
    for host, guests in COATS['horses'].items():
        before, coats, after = read_list(data, HORSE + host)
        vanilla, added = len(coats), []
        for guest in guests:
            for coat in read_list(data, HORSE + guest)[1]:
                added.append(guest)
                coats.append(no_preload(coat))
        lists[HORSE + host] = before + '\n'.join(coats) + after
        rows.append((HORSE + host, vanilla, added))
    write_part(main_dir / 'Horses', 'Fresh Coats - Horses', lists)
    return lists, rows


def build_bigger_horses(horses, rows, out):
    """Same horse lists with Bigger Horses' sizes on every coat."""
    count = {model: vanilla + len(added) for model, vanilla, added in rows}
    for folder, sizes in COATS['biggerHorses'].items():
        lists = {}
        for host, size in sizes.items():
            text, resized = re.subn(r'<scale value="[^"]+" />', f'<scale value="{size}" />', horses[HORSE + host])
            if resized != count[HORSE + host]:
                raise SystemExit(f'{host}: {count[HORSE + host]} coats but {resized} sizes, so some would stay small')
            lists[HORSE + host] = text
        write_part(out / folder, f'Fresh Coats - {folder}', lists)


# ---- COAT NUMBERS ----

def numbers(first, count):
    return str(first) if count == 1 else f'{first}-{first + count - 1}'


def coat_numbers(animals, horses):
    """COAT-NUMBERS.md, so nobody has to count."""
    animals = sorted(animals, key=lambda a: a['folder'])
    lines = ['# Coat numbers', '',
             'Numbers start at 0. Vanilla coats keep the numbers they always had.', '',
             '## Animals', '', '| Animal | Model | Vanilla | Online |', '|---|---|---|---|']
    for a in animals:
        if a['added']:
            lines.append(f"| {a['folder']} | `{a['model']}` | {numbers(0, a['vanilla'])} "
                         f"| {numbers(a['vanilla'], a['added'])} |")
    lines += ['', '## Specials', '', '| Animal | Model | Special looks |', '|---|---|---|']
    for a in animals:
        if a['looks']:
            first = a['vanilla'] + a['added']
            named = ', '.join(f'{name} ({first + i})' for i, name in enumerate(a['looks']))
            lines.append(f"| {a['folder']} | `{a['model']}` | {named} |")
    lines += ['', '## Horses', '',
              'A coat listed twice has two versions in the game, so both are in.', '',
              '| Horse | Vanilla | Online |', '|---|---|---|']
    for model, vanilla, added in horses:
        named = ', '.join(f"{g.replace('_', ' ')} ({vanilla + i})" for i, g in enumerate(added))
        lines.append(f'| `{model}` | {numbers(0, vanilla)} | {named} |')
    return '\n'.join(lines) + '\n'


def write_zip(folder, path):
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
        for f in sorted(p for p in folder.rglob('*') if p.is_file()):
            z.write(f, f.relative_to(folder).as_posix())
    print(f'Built {path}')


def main():
    ap = argparse.ArgumentParser(description='Build Fresh Coats from your own game files.')
    ap.add_argument('--data', type=Path, default=ROOT / 'game-data', help='folder the extractor wrote to')
    ap.add_argument('--out', type=Path, default=ROOT / 'dist', help='where the finished mod goes')
    args = ap.parse_args()

    mod, bigger = args.out / 'FreshCoats', args.out / 'FreshCoats-BiggerHorsesCompatible'
    for old in (mod, bigger):
        shutil.rmtree(old, ignore_errors=True)
    main_dir = mod / 'lml' / 'Fresh Coats'

    animals = [build_animal(args.data, a, main_dir, mod / 'Optional' / 'Specials') for a in COATS['animals']]
    lists, horses = build_horses(args.data, main_dir)
    build_bigger_horses(lists, horses, bigger)

    table = coat_numbers(animals, horses)
    write(ROOT / 'COAT-NUMBERS.md', table)
    write(mod / 'COAT-NUMBERS.md', table)
    shutil.copy(ROOT / 'docs' / 'player-readme.md', mod / 'README.md')
    shutil.copy(ROOT / 'docs' / 'bigger-horses-readme.md', bigger / 'README.md')
    for folder in (mod, main_dir, bigger):
        shutil.copy(ROOT / 'LICENSE.txt', folder / 'LICENSE.txt')

    print(f"{sum(a['added'] for a in animals)} Online coats for {sum(a['added'] > 0 for a in animals)} animals, "
          f'{len({g for _, _, added in horses for g in added})} for horses')
    write_zip(mod, args.out / f'FreshCoats-{VERSION}.zip')
    write_zip(bigger, args.out / f'FreshCoats-BiggerHorsesCompatible-{VERSION}.zip')


if __name__ == '__main__':
    main()
