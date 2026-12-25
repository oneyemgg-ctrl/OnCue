using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Text;
using System.Threading.Tasks;
using System.Windows.Forms;

[assembly: AssemblyTitle("OnCue Creator Edition Setup")]
[assembly: AssemblyDescription("Windows installer for OnCue 4.3.0")]
[assembly: AssemblyProduct("OnCue")]
[assembly: AssemblyCompany("ONE YEM")]
[assembly: AssemblyFileVersion("4.3.0.0")]
[assembly: AssemblyVersion("4.3.0.0")]

internal static class Setup
{
    [STAThread]
    static int Main(string[] args)
    {
        if (args.Length == 2 && args[0] == "--verify")
        {
            try
            {
                using (var report = new StreamWriter(args[1], false, new UTF8Encoding(false)))
                {
                    return Run(true, delegate(string line) { lock (report) { report.WriteLine(line); report.Flush(); } });
                }
            }
            catch (Exception error) { File.WriteAllText(args[1], error.ToString()); return 1; }
        }
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new InstallerWindow());
        return 0;
    }

    private static void Unpack(string name, string path)
    {
        using (Stream source = Assembly.GetExecutingAssembly().GetManifestResourceStream(name))
        {
            if (source == null) throw new InvalidDataException("Missing installer component: " + name);
            using (FileStream target = new FileStream(path, FileMode.CreateNew)) source.CopyTo(target);
        }
    }

    internal static int Run(bool verify, Action<string> log)
    {
        string temp = Path.Combine(Path.GetTempPath(), "OnCueSetup-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(temp);
        try
        {
            string zip = Path.Combine(temp, "payload.zip");
            string script = Path.Combine(temp, "install.ps1");
            Unpack("OnCue.Payload", zip);
            Unpack("OnCue.Install", script);
            string ps = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.System),
                                     @"WindowsPowerShell\v1.0\powershell.exe");
            var command = "& ([ScriptBlock]::Create([IO.File]::ReadAllText($env:ONCUE_SETUP_SCRIPT)))";
            var info = new ProcessStartInfo(ps, "-NoLogo -NoProfile -NonInteractive -EncodedCommand " +
                         Convert.ToBase64String(Encoding.Unicode.GetBytes(command)));
            info.UseShellExecute = false;
            info.CreateNoWindow = true;
            info.RedirectStandardOutput = true;
            info.RedirectStandardError = true;
            info.WorkingDirectory = temp;
            info.EnvironmentVariables["ONCUE_SETUP_SCRIPT"] = script;
            info.EnvironmentVariables["ONCUE_SETUP_PAYLOAD"] = zip;
            info.EnvironmentVariables["ONCUE_SETUP_VERIFY"] = verify ? "1" : "0";
            using (Process child = new Process())
            {
                child.StartInfo = info;
                child.OutputDataReceived += delegate(object s, DataReceivedEventArgs e) { if (e.Data != null) log(e.Data); };
                child.ErrorDataReceived += delegate(object s, DataReceivedEventArgs e) { if (e.Data != null) log(e.Data); };
                child.Start();
                child.BeginOutputReadLine();
                child.BeginErrorReadLine();
                child.WaitForExit();
                return child.ExitCode;
            }
        }
        finally
        {
            // This is the GUID-named directory created by this instance only.
            try { Directory.Delete(temp, true); } catch { }
        }
    }
}

internal sealed class InstallerWindow : Form
{
    private Label status;
    private TextBox console;
    private Button close;
    private Button retry;
    private bool busy;
    public InstallerWindow()
    {
        Text = "OnCue 4.3.0 Setup"; Icon = System.Drawing.Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        StartPosition = FormStartPosition.CenterScreen;
        ClientSize = new Size(590, 398);
        MinimumSize = new Size(545, 400);
        MaximizeBox = false;
        Font = new Font("Segoe UI", 10);
        BackColor = Color.FromArgb(15, 17, 20);
        ForeColor = Color.White;
        var heading = new Label {Text="OnCue", ForeColor=Color.FromArgb(200, 246, 106), Font=new Font("Segoe UI",26,FontStyle.Bold), Location=new Point(23,15), AutoSize=true};
        Controls.Add(heading);
        var version = new Label {Text="WINDOWS  /  4.3.0", ForeColor=Color.FromArgb(186,190,204), Font=new Font("Segoe UI",10,FontStyle.Regular), Location=new Point(26,59), AutoSize=true};
        Controls.Add(version);
        status = new Label {Text="Preparing your PC...", Location=new Point(25,94), Size=new Size(540,27), Anchor=AnchorStyles.Top|AnchorStyles.Left|AnchorStyles.Right, Font=new Font("Segoe UI",13,FontStyle.Bold)};
        Controls.Add(status);
        console = new TextBox {Multiline=true, ReadOnly=true, ScrollBars=ScrollBars.Vertical, WordWrap=true, Location=new Point(25,132), Size=new Size(540,202), Anchor=AnchorStyles.Top|AnchorStyles.Bottom|AnchorStyles.Left|AnchorStyles.Right, BackColor=Color.FromArgb(26,29,34), ForeColor=Color.FromArgb(232,234,239), BorderStyle=BorderStyle.FixedSingle, Font=new Font("Consolas",10)};
        Controls.Add(console);
        close = new Button {Text="Close", Location=new Point(454,350), Size=new Size(111,35), Anchor=AnchorStyles.Bottom|AnchorStyles.Right, Enabled=false, FlatStyle=FlatStyle.Flat, BackColor=Color.FromArgb(35,39,45), ForeColor=Color.White};
        close.Click += delegate { Close(); }; Controls.Add(close);
        retry = new Button {Text="Try again", Location=new Point(329,350), Size=new Size(111,35), Anchor=AnchorStyles.Bottom|AnchorStyles.Right, Enabled=false, Visible=false, FlatStyle=FlatStyle.Flat, BackColor=Color.FromArgb(200,246,106), ForeColor=Color.FromArgb(16,18,14)};
        retry.Click += delegate { StartSetup(); }; Controls.Add(retry);
        FormClosing += delegate(object sender, FormClosingEventArgs e) { if (busy) { e.Cancel = true; } };
        Shown += delegate { StartSetup(); };
    }
    private async void StartSetup()
    {
        if (busy) return;
        busy=true; close.Enabled=false; retry.Visible=false; retry.Enabled=false;
        status.Text="Installing OnCue..."; console.Clear();
        int result=1;
        try { result=await Task.Run(() => Setup.Run(false, Append)); }
        catch(Exception error) { Append(error.Message); }
        busy=false; close.Enabled=true; retry.Visible=result!=0; retry.Enabled=result!=0;
        status.Text=result==0 ? "Setup complete" : "Setup needs attention";
        status.ForeColor=result==0 ? Color.FromArgb(120,229,190) : Color.FromArgb(255,160,135);
    }
    private void Append(string line)
    {
        if (IsDisposed) return;
        if (InvokeRequired) { BeginInvoke((Action<string>)Append,line); return; }
        console.AppendText(line+Environment.NewLine);
    }
}
