# Fresh Coats

All Online animal and horse coats in RDR2 story mode, nothing replaced.

**Just want to play with it?** Download it from [Nexus Mods](https://www.nexusmods.com/reddeadredemption2/mods/12384). This page is for people who want to see how it works, change it or keep their own version going.

- 44 Online coats for 14 animals and 46 Online horse coats
- Vanilla coats keep their numbers, Online coats go after them
- Optional Specials: glowing eyes, spirit animals, wounded and half-eaten looks
- Every coat number is in [COAT-NUMBERS.md](COAT-NUMBERS.md)

## What's in here

| File | What it does |
|---|---|
| `coats.json` | Which animals, horses and Specials go in. Most changes happen here |
| `extract/` | Reads the coat lists from your own game |
| `build.py` | Puts the lists together and makes the zips |
| `docs/` | The READMEs that go in the downloads |

There are no game files in here. You make them from your own copy of RDR2 with the steps below.

## Build it

You need:

- RDR2 on PC
- [Python 3.10](https://www.python.org/downloads/) or newer
- [.NET 10 SDK](https://dotnet.microsoft.com/download)
- CodeX by dexyfex, with RDR2 support

Then, in this folder (change the paths to yours):

```
dotnet build extract -c Release -o extract/out -p:CodeXDir="C:\path\to\CodeX"
extract\out\extract.exe "C:\path\to\Red Dead Redemption 2" coats.json game-data
python build.py
```

The finished mod and both zips land in `dist`. The extractor only reads your game files, it never changes them.

## Change it

- **Leave out an animal:** delete its block in `coats.json`
- **Move a horse coat:** put it under a different horse in `horses`
- **Leave out one look:** add its name to that animal's `skip`

Please keep vanilla coats first. Other mods and saves pick coats by number, so moving them changes animals people already have.

Two things I learned the hard way:

- The foxhound's bloody look crashes the game, so it stays in `skip`
- The rabbit's only Online coat is its see-through spirit look, so it's a Special

## Fork it

Go for it! You can change it, use parts of it and publish your own version, as long as you credit Fresh Coats by bitofmoss. Please don't re-upload it unchanged to other sites or sell it. The full version is in [LICENSE.txt](LICENSE.txt).

## Credits

- **bitofmoss:** Fresh Coats
- **Rockstar Games:** all the coats, textures and models
- **Daan:** [Online Content Unlocker](https://www.nexusmods.com/reddeadredemption2/mods/1688)
- **Lenny:** Lenny's Mod Loader
- **dexyfex:** CodeX, which reads the game files
- **[Bigger Horses](https://www.nexusmods.com/reddeadredemption2/mods/829):** horse sizes in the optional Bigger Horses file

Not affiliated with Rockstar Games.
