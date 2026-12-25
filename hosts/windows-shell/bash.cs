// AIGenEnv Windows shell wrapper. It stands where a coding agent expects Git Bash and runs each
// command inside srt. If the fence cannot run, the command does not run. Only a session that has nothing to
// do with an AIGenEnv project gets the real Git Bash: the setting that names this program applies to every folder.
// Compiled by install/windows.ps1 with PowerShell 5.1 Add-Type, so the language is C# 5.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;

static class FenceShell
{
    const int Refused = 125;
    const int OutputGraceMs = 2000;
    const string WorktreesSuffix = ".worktrees";
    static readonly string Private = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), ".aigenenv");
    static readonly string[] CertificateNames = { "GIT_SSL_CAINFO", "SSL_CERT_FILE", "NODE_EXTRA_CA_CERTS" };
    static readonly string[] SecretWords = { "TOKEN", "SECRET", "PASSWORD", "KEY", "CREDENTIAL" };
    static readonly string[] PassedPrefixes = { "UV_", "PYTHON", "NODE_", "pnpm_config_", "PNPM_", "PLAYWRIGHT_", "AIGENENV_", "CLAUDECODE", "LANG", "LC_" };
    static readonly string[] PassedNames = { "GIT_SSL_CAINFO", "SSL_CERT_FILE", "CI" };

    static int Main(string[] args)
    {
        string git = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "Git", "bin");
        string repo = FindProject(Environment.CurrentDirectory);
        // A project's session has the variable, so a command that left the project's folder is refused below.
        if (repo == null && String.IsNullOrEmpty(Environment.GetEnvironmentVariable("AIGENENV_AGENT"))) return RunGitBash(git);
        if (args.Length == 1 && args[0] == "--version") args = new[] { "-c", "bash --version" };
        bool hasCommand = false, login = false;
        for (int i = 0; i < args.Length - 1; i++)
        {
            string a = args[i];
            if (a == "--login") login = true;
            if (!a.StartsWith("-") || a.StartsWith("--")) continue;
            if (a.Contains("c")) hasCommand = true;
            if (a.Contains("l")) login = true;
        }
        if (!hasCommand) return Refuse("only 'bash -c <command>' is supported");

        string programs = Directory.GetParent(AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\')).FullName;
        string srt = Path.Combine(programs, "agents", "srt.cmd");
        if (!File.Exists(srt)) return Refuse("srt is not installed: " + srt);
        if (repo == null) return Refuse("not a folder of an AIGenEnv project set up on this PC: " + Environment.CurrentDirectory);
        string settings = FenceSettings(repo);
        string temp = repo + WorktreesSuffix + "\\.tmp";
        if (!Directory.Exists(temp)) return Refuse("temporary folder not found: " + temp);
        UseInside("PYTHONPATH", Path.Combine(programs, "fenced-python"));
        foreach (string name in CertificateNames) UseInside(name, Path.Combine(programs, "certificates.pem"));
        if (!File.Exists(Path.Combine(git, "bash.exe"))) return Refuse("Git Bash not found: " + git);

        string command = args[args.Length - 1];
        string file = Path.Combine(temp, "cmd-" + Guid.NewGuid().ToString("N") + ".sh");
        var clock = Stopwatch.StartNew();
        int code = Refused;
        try
        {
            KillChildrenWithThisProcess();
            File.WriteAllText(file, Exports() + command.Replace("\r\n", "\n") + "\n", new UTF8Encoding(false));
            code = Run(srt, settings, git, file, login);
        }
        catch (Exception error)
        {
            code = Refuse(error.Message);
        }
        finally
        {
            try { File.Delete(file); } catch (IOException) { } catch (UnauthorizedAccessException) { }
        }
        Log(command, code, clock.ElapsedMilliseconds);
        return code;
    }

    // The project is found from the folder, not from a variable: the VS Code panel starts Claude Code with
    // the same user settings for every project.
    static string FindProject(string folder)
    {
        for (var at = new DirectoryInfo(folder); at != null; at = at.Parent)
        {
            if (File.Exists(FenceSettings(at.FullName))) return at.FullName;
            if (!at.FullName.EndsWith(WorktreesSuffix, StringComparison.OrdinalIgnoreCase)) continue;
            string repo = at.FullName.Substring(0, at.FullName.Length - WorktreesSuffix.Length);
            if (File.Exists(FenceSettings(repo))) return repo;
        }
        return null;
    }

    // hosts/pc.py (project_key) computes the same folder name.
    static string FenceSettings(string repo)
    {
        byte[] hash;
        using (var sha = SHA256.Create()) hash = sha.ComputeHash(Encoding.UTF8.GetBytes(repo.ToLowerInvariant()));
        string key = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant().Substring(0, 16);
        return Path.Combine(Private, "projects", key, "fence.json");
    }

    static void UseInside(string name, string path)
    {
        if (File.Exists(path) || Directory.Exists(path)) Environment.SetEnvironmentVariable(name, path);
    }

    static int Refuse(string why)
    {
        Console.Error.WriteLine("aigenenv: command not run, the fence is not available (" + why + ")");
        return Refused;
    }

    static int RunGitBash(string git)
    {
        string line = Environment.CommandLine.TrimStart();
        int end = line.StartsWith("\"") ? line.IndexOf('"', 1) + 1 : (line + " ").IndexOf(' ');
        var start = new ProcessStartInfo(Path.Combine(git, "bash.exe"), line.Substring(end).TrimStart());
        try { return Relay(start, true); }
        catch (System.ComponentModel.Win32Exception error) { return Refuse(error.Message); }
    }

    static int Run(string srt, string settings, string git, string file, bool login)
    {
        string unixFile = "/" + Char.ToLowerInvariant(file[0]) + file.Substring(2).Replace('\\', '/');
        var start = new ProcessStartInfo(srt, "--settings \"" + settings + "\" bash " + (login ? "-l " : "") + unixFile);
        start.WorkingDirectory = Environment.CurrentDirectory;
        // With WSL installed, System32\bash.exe would be found first.
        start.EnvironmentVariables["PATH"] = git + ";" + Environment.GetEnvironmentVariable("PATH");
        return Relay(start, false);
    }

    static int Relay(ProcessStartInfo start, bool withInput)
    {
        start.UseShellExecute = false;
        start.CreateNoWindow = true; // the VS Code panel has no console, and a black window would flash up
        start.RedirectStandardInput = true;
        start.RedirectStandardOutput = true;
        start.RedirectStandardError = true;
        using (var process = Process.Start(start))
        {
            Stream input = process.StandardInput.BaseStream;
            if (withInput) Console.OpenStandardInput().CopyToAsync(input).ContinueWith(copied => { var seen = copied.Exception; try { input.Close(); } catch (IOException) { } });
            else input.Close();
            Task output = process.StandardOutput.BaseStream.CopyToAsync(Console.OpenStandardOutput());
            Task errors = process.StandardError.BaseStream.CopyToAsync(Console.OpenStandardError());
            process.WaitForExit();
            // A background child may keep the pipe open; it ends with this process.
            Task.WaitAll(new[] { output, errors }, OutputGraceMs);
            return process.ExitCode;
        }
    }

    // srt starts the command with a fresh environment, so what a command needs is written into its file.
    static string Exports()
    {
        var text = new StringBuilder();
        foreach (DictionaryEntry entry in Environment.GetEnvironmentVariables())
        {
            string name = (string)entry.Key;
            if (!IsPassed(name) || IsSecret(name)) continue;
            text.Append("export ").Append(name).Append("='").Append(((string)entry.Value).Replace("'", "'\\''")).Append("'\n");
        }
        return text.ToString();
    }

    static bool IsPassed(string name)
    {
        foreach (char c in name) if (!(Char.IsLetterOrDigit(c) && c < 128) && c != '_') return false;
        if (Array.IndexOf(PassedNames, name) >= 0) return true;
        foreach (string prefix in PassedPrefixes) if (name.StartsWith(prefix, StringComparison.Ordinal)) return true;
        return false;
    }

    static bool IsSecret(string name)
    {
        string upper = name.ToUpperInvariant();
        foreach (string word in SecretWords) if (upper.Contains(word)) return true;
        return false;
    }

    static void Log(string command, int code, long ms)
    {
        string folder = Path.Combine(Private, "logs");
        if (!Directory.Exists(folder)) return;
        DateTime now = DateTime.Now;
        string agent = Environment.GetEnvironmentVariable("AIGENENV_AGENT") ?? "";
        string line = "{\"time\":" + Json(now.ToString("yyyy-MM-ddTHH:mm:sszzz", CultureInfo.InvariantCulture))
            + ",\"agent\":" + Json(agent) + ",\"cwd\":" + Json(Environment.CurrentDirectory)
            + ",\"command\":" + Json(command) + ",\"exit\":" + code + ",\"ms\":" + ms
            + ",\"isolated\":" + (code == Refused ? "false" : "true") + "}\n";
        string file = Path.Combine(folder, "commands-" + now.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture) + ".jsonl");
        for (int attempt = 0; attempt < 20; attempt++)
        {
            try { File.AppendAllText(file, line, new UTF8Encoding(false)); return; }
            catch (IOException) { System.Threading.Thread.Sleep(25); } // another command is writing
        }
        Console.Error.WriteLine("aigenenv: the command log could not be written: " + file);
    }

    static string Json(string value)
    {
        var text = new StringBuilder("\"");
        foreach (char c in value)
        {
            if (c == '"' || c == '\\') text.Append('\\').Append(c);
            else if (c < ' ') text.Append("\\u").Append(((int)c).ToString("x4"));
            else text.Append(c);
        }
        return text.Append('"').ToString();
    }

    // Windows Job Object: when this process ends, normally or killed, everything it started ends.
    static void KillChildrenWithThisProcess()
    {
        IntPtr job = CreateJobObject(IntPtr.Zero, null);
        var limits = new ExtendedLimits();
        limits.Basic.LimitFlags = KillOnJobClose;
        int size = Marshal.SizeOf(typeof(ExtendedLimits));
        IntPtr memory = Marshal.AllocHGlobal(size);
        try
        {
            Marshal.StructureToPtr(limits, memory, false);
            if (job == IntPtr.Zero || !SetInformationJobObject(job, ExtendedLimitInformation, memory, (uint)size)
                || !AssignProcessToJobObject(job, Process.GetCurrentProcess().Handle))
                Console.Error.WriteLine("aigenenv: job object not set, error " + Marshal.GetLastWin32Error());
        }
        finally { Marshal.FreeHGlobal(memory); }
    }

    const uint KillOnJobClose = 0x2000;
    const int ExtendedLimitInformation = 9;

    [StructLayout(LayoutKind.Sequential)]
    struct BasicLimits
    {
        public long PerProcessUserTimeLimit, PerJobUserTimeLimit;
        public uint LimitFlags;
        public UIntPtr MinimumWorkingSetSize, MaximumWorkingSetSize;
        public uint ActiveProcessLimit;
        public UIntPtr Affinity;
        public uint PriorityClass, SchedulingClass;
    }

    [StructLayout(LayoutKind.Sequential)]
    struct IoCounters { public ulong ReadOps, WriteOps, OtherOps, ReadBytes, WriteBytes, OtherBytes; }

    [StructLayout(LayoutKind.Sequential)]
    struct ExtendedLimits
    {
        public BasicLimits Basic;
        public IoCounters Io;
        public UIntPtr ProcessMemoryLimit, JobMemoryLimit, PeakProcessMemoryUsed, PeakJobMemoryUsed;
    }

    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    static extern IntPtr CreateJobObject(IntPtr attributes, string name);
    [DllImport("kernel32.dll", SetLastError = true)]
    static extern bool SetInformationJobObject(IntPtr job, int kind, IntPtr info, uint length);
    [DllImport("kernel32.dll", SetLastError = true)]
    static extern bool AssignProcessToJobObject(IntPtr job, IntPtr process);
}
