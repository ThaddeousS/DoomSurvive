// The game's double-click launcher (<Title>.exe), compiled by tools/build/build_release.py, which
// fills in @TITLE@, @IWAD@ and @VERSION@. It starts the engine beside it on our package only
// (so the engine never offers or picks another game on the PC) with the player's settings,
// saves and screenshots in a folder of our own, away from any UZDoom setup:
// userdata\ beside the game, or %LOCALAPPDATA%\<Title> where that can't be written to.
// C# 5 only: the compiler that comes with Windows takes nothing newer.
using System;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Text;
using System.Windows.Forms;

[assembly: AssemblyTitle("@TITLE@")]
[assembly: AssemblyProduct("@TITLE@")]
[assembly: AssemblyVersion("@VERSION@")]
[assembly: AssemblyFileVersion("@VERSION@")]

static class Launcher
{
	const string Title = "@TITLE@";
	const string Iwad = "@IWAD@";

	[STAThread]
	static int Main(string[] extra)
	{
		try
		{
			string dir = AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
			string engine = Path.Combine(dir, "uzdoom.exe");
			string game = Path.Combine(dir, Iwad);
			foreach (string need in new string[] { engine, Path.Combine(dir, "uzdoom.pk3"), game })
				if (!File.Exists(need))
					return Fail("A game file is missing:\n" + need + "\n\nUnpack the whole folder before playing.");

			string user = UserFolder(dir);
			string saves = Path.Combine(user, "saves");
			string shots = Path.Combine(user, "screenshots");
			Directory.CreateDirectory(saves);
			Directory.CreateDirectory(shots);

			StringBuilder args = new StringBuilder();
			Add(args, "-iwad", game);
			Add(args, "-config", Path.Combine(user, "settings.ini"));
			Add(args, "-savedir", saves);
			Add(args, "-shotdir", shots);
			// load a level's models and textures with the level, not at the first look at them (a stall of over a second)
			args.Append(" +set gl_precache 1");
			foreach (string a in extra) args.Append(" \"").Append(a).Append('"');

			ProcessStartInfo start = new ProcessStartInfo(engine, args.ToString().Trim());
			start.WorkingDirectory = dir;
			start.UseShellExecute = false;
			using (Process p = Process.Start(start))
			{
				p.WaitForExit();	// stays with the game, so a store or shortcut sees it running
				return p.ExitCode;
			}
		}
		catch (Exception e)
		{
			return Fail("The game couldn't be started.\n\n" + e.Message);
		}
	}

	static void Add(StringBuilder args, string option, string path)
	{
		args.Append(' ').Append(option).Append(" \"").Append(path).Append('"');
	}

	// userdata\ beside the game if files can be made there, else the user's own app folder.
	static string UserFolder(string dir)
	{
		string own = Path.Combine(dir, "userdata");
		try
		{
			Directory.CreateDirectory(own);
			string probe = Path.Combine(own, "write.tmp");
			File.WriteAllText(probe, "");
			File.Delete(probe);
			return own;
		}
		catch (UnauthorizedAccessException) { }
		catch (IOException) { }
		string local = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), Title);
		Directory.CreateDirectory(local);
		return local;
	}

	static int Fail(string message)
	{
		MessageBox.Show(message, Title, MessageBoxButtons.OK, MessageBoxIcon.Error);
		return 1;
	}
}
