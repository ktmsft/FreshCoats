// Pulls the coat lists Fresh Coats needs out of your own copy of the game.
// Only reads the game's files, never changes them.
using System.Text.Json;
using System.Text.RegularExpressions;
using CodeX.Core.Engine;
using CodeX.Core.Utilities;
using CodeX.Games.RDR2;
using CodeX.Games.RDR2.Files;
using CodeX.Games.RDR2.RPF8;
using Console = System.Console;

if (args.Length != 3)
{
    Console.WriteLine("Usage: extract <game folder> <coats.json> <output folder>");
    return 1;
}
var gameDir = Path.GetFullPath(args[0]);
var models = ReadModels(args[1]);
var outDir = Directory.CreateDirectory(args[2]).FullName;

// oldest to newest, so an update's version replaces the original
string[] archives = { "packs_0.rpf", "packs_1.rpf", "update_1.rpf", "update_2.rpf", "update_3.rpf", "update_4.rpf" };

Rpf8Crypto.Init(gameDir);
foreach (var name in File.ReadAllLines(Path.Combine(AppContext.BaseDirectory, "names.txt")))
    JenkIndex.Ensure(name, "");

var game = new RDR2Game();
typeof(Game).GetProperty("GameFolder")!.SetValue(game, gameDir);
var files = new Rpf8FileManager(game);
files.InitFileTypes();

var wanted = models.ToDictionary(m => JenkHash.GenHash(m), m => m);
// clear old lists, so a missing one can't slip by
foreach (var model in models) File.Delete(Path.Combine(outDir, model + ".xml"));

var found = new Dictionary<string, (string Archive, string Xml)>();
foreach (var archive in archives)
{
    var path = Path.Combine(gameDir, archive);
    var rpf = new Rpf8File(path, archive);
    using (var stream = OpenRead(path))
    using (var reader = new BinaryReader(stream))
        rpf.ReadStructure(reader);

    foreach (var entry in Walk(rpf))
    {
        if (entry is not Rpf8FileEntry file || file.FileExtId.ToString() != "ymt") continue;
        if (!wanted.TryGetValue(Convert.ToUInt32(file.FileHash.Hex.Replace("0x", ""), 16), out var model)) continue;
        var xml = ToXml(file, Extract(file, path));
        if (found.TryGetValue(model, out var last) && last.Archive == archive && last.Xml != xml)
            Console.WriteLine($"Heads up: {archive} has two different {model} lists, using {file.Path}");
        File.WriteAllText(Path.Combine(outDir, model + ".xml"), xml);
        found[model] = (archive, xml);
    }
    Console.WriteLine($"Checked {archive}");
}

var missing = models.Where(m => !found.ContainsKey(m)).ToList();
Console.WriteLine($"Got {found.Count} of {models.Count} coat lists");
foreach (var m in missing) Console.WriteLine($"Missing: {m}");
return missing.Count == 0 ? 0 : 1;

// every animal and horse named in coats.json
static List<string> ReadModels(string path)
{
    using var json = JsonDocument.Parse(File.ReadAllText(path));
    var names = new SortedSet<string>(StringComparer.Ordinal);
    foreach (var animal in json.RootElement.GetProperty("animals").EnumerateArray())
    {
        names.Add(animal.GetProperty("model").GetString()!);
        names.Add(animal.GetProperty("online").GetString()!);
    }
    foreach (var host in json.RootElement.GetProperty("horses").EnumerateObject())
    {
        names.Add("a_c_horse_" + host.Name);
        foreach (var guest in host.Value.EnumerateArray()) names.Add("a_c_horse_" + guest.GetString());
    }
    return names.ToList();
}

// shared read, so it works while something else has the file open
static FileStream OpenRead(string path) => new(path, FileMode.Open, FileAccess.Read, FileShare.ReadWrite);

static IEnumerable<GameArchiveEntry> Walk(GameArchive archive)
{
    foreach (var entry in archive.AllEntries ?? new()) yield return entry;
    foreach (var child in archive.Children ?? new())
        foreach (var entry in Walk(child)) yield return entry;
}

static byte[] Extract(Rpf8FileEntry file, string path)
{
    var data = file.Archive.ExtractFile(file, false);
    if (data != null) return data;
    using var stream = OpenRead(path);
    using var reader = new BinaryReader(stream);
    var rpf = (Rpf8File)file.Archive;
    data = file switch
    {
        Rpf8ResourceFileEntry r => rpf.ExtractFileResource(r, reader, false),
        Rpf8BinaryFileEntry b => rpf.ExtractFileBinary(b, reader, false),
        _ => null
    };
    return data ?? throw new Exception($"Could not read {file.Path}");
}

string ToXml(Rpf8FileEntry file, byte[] data)
{
    string xml = null;
    try { xml = files.ConvertToXml(file, data, out _, out object _, null); }
    catch (Exception) { }  // some lists need the direct way below
    if (string.IsNullOrEmpty(xml))
    {
        var pso = new PsoFile(file);
        pso.Load(data);
        xml = pso.ReadRootObject().ToXml();
    }
    return Regex.Replace(xml, "\r\n?", "\n");
}
