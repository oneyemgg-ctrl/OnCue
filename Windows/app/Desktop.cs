using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.IO;
using System.Net;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;

[assembly:System.Reflection.AssemblyTitle("OnCue")]
[assembly:System.Reflection.AssemblyProduct("OnCue")]
[assembly:System.Reflection.AssemblyCompany("ONE YEM")]
[assembly:System.Reflection.AssemblyFileVersion("4.3.0.0")]

sealed class Engine : IDisposable {
    readonly string root=AppDomain.CurrentDomain.BaseDirectory;
    readonly object gate=new object();
    Process process; string token="", url=""; bool closed;
    public string Error="";
    public Engine(){}
    public void Ensure(){
        lock(gate){
            if(closed)return;
            if(process!=null&&!process.HasExited)return;
            if(process!=null)process.Dispose();
            token="";url="";
            string path=Path.Combine(root,"python-path.txt");
            string python=File.Exists(path)?File.ReadAllText(path).Trim():"python.exe";
            ProcessStartInfo info=new ProcessStartInfo(python,"-B -S -u \""+Path.Combine(root,"oncue.py")+"\" --no-browser");
            info.WorkingDirectory=root;info.UseShellExecute=false;info.CreateNoWindow=true;info.RedirectStandardOutput=true;info.RedirectStandardError=true;
            info.EnvironmentVariables["ONCUE_INTERNET"]="0";
            string cloud=Path.Combine(root,"cloudflared-path.txt");
            if(File.Exists(cloud))info.EnvironmentVariables["ONCUE_CLOUDFLARED"]=File.ReadAllText(cloud).Trim();
            process=new Process();process.StartInfo=info;
            process.OutputDataReceived+=(o,e)=>{if(e.Data==null)return;string line=e.Data.Trim();if(line.StartsWith("http://127.0.0.1:")&&line.Contains("/host#")){
                int index=line.IndexOf("/host#"); lock(gate){url=line.Substring(0,index);token=line.Substring(index+6);Error="";}
            }else if(line.StartsWith("Port in use"))Error=line;};
            process.ErrorDataReceived+=(o,e)=>{if(e.Data!=null&&e.Data.Contains("Port in use"))Error="Finding another available connection...";};
            try{process.Start();process.BeginOutputReadLine();process.BeginErrorReadLine();}
            catch{Error="Python could not start. Re-run the installer.";process.Dispose();process=null;throw;}
        }
    }
    public Dictionary<string,object> Call(string action,object body){
        string host,key;lock(gate){host=url;key=token;}
        if(string.IsNullOrEmpty(key))throw new Exception(string.IsNullOrEmpty(Error)?"Starting OnCue service...":Error);
        var req=(HttpWebRequest)WebRequest.Create(host+"/pc/"+action);
        req.Proxy=null;req.Method="POST";req.ContentType="application/json";req.Timeout=10000;req.ReadWriteTimeout=10000;
        req.Headers["Origin"]=host;req.Headers["X-Host"]=key;req.Headers["X-OnCue"]="1";
        var js=new JavaScriptSerializer();js.MaxJsonLength=4000000;
        byte[] data=Encoding.UTF8.GetBytes(js.Serialize(body??new Dictionary<string,object>()));
        req.ContentLength=data.Length;using(var stream=req.GetRequestStream())stream.Write(data,0,data.Length);
        try{using(var res=req.GetResponse())using(var reader=new StreamReader(res.GetResponseStream()))return js.Deserialize<Dictionary<string,object>>(reader.ReadToEnd());}
        catch(WebException e){if(e.Response!=null){using(var reader=new StreamReader(e.Response.GetResponseStream())){var err=js.Deserialize<Dictionary<string,object>>(reader.ReadToEnd());throw new Exception(Convert.ToString(err["error"]));}}throw new Exception("Connection lost. OnCue will reconnect.");}
    }
    public void Dispose(){
        lock(gate){closed=true;}
        try{Call("shutdown",null);}catch{}
        lock(gate){if(process!=null){try{if(!process.WaitForExit(5000))process.Kill();}catch{}process.Dispose();process=null;}}
    }
}
static class Look {
    public static readonly Color Bg=Color.FromArgb(15,18,22), Side=Color.FromArgb(19,23,27), Card=Color.FromArgb(23,28,33), Border=Color.FromArgb(48,56,62), Ink=Color.FromArgb(242,246,244), Dim=Color.FromArgb(160,172,179), Lime=Color.FromArgb(200,246,106), Field=Color.FromArgb(14,18,22);
    public static GraphicsPath Round(Rectangle r,int a){var p=new GraphicsPath();int d=a*2; p.AddArc(r.X,r.Y,d,d,180,90);p.AddArc(r.Right-d,r.Y,d,d,270,90);p.AddArc(r.Right-d,r.Bottom-d,d,d,0,90);p.AddArc(r.X,r.Bottom-d,d,d,90,90);p.CloseFigure();return p;}
}
sealed class Surface:Panel {
    public Color Line=Look.Border; public int Radius=12; public Surface(){DoubleBuffered=true;BackColor=Look.Card;SetStyle(ControlStyles.ResizeRedraw,true);}
    protected override void OnPaint(PaintEventArgs e){var g=e.Graphics;g.SmoothingMode=SmoothingMode.AntiAlias;using(var path=Look.Round(new Rectangle(0,0,Width-1,Height-1),Radius))using(var pen=new Pen(Line)){g.DrawPath(pen,path);}base.OnPaint(e);}
    protected override void OnResize(EventArgs e){base.OnResize(e);if(Width>32&&Height>32){using(var p=Look.Round(new Rectangle(0,0,Width,Height),Radius)){var old=Region;Region=new Region(p);if(old!=null)old.Dispose();}}}
}
sealed class ActionButton:Button{
    public bool Primary, Nav, Active; bool hover, down;
    public ActionButton(){FlatStyle=FlatStyle.Flat;FlatAppearance.BorderSize=0;UseVisualStyleBackColor=false;Cursor=Cursors.Hand;DoubleBuffered=true;Font=new Font("Segoe UI",10,FontStyle.Bold);SetStyle(ControlStyles.ResizeRedraw|ControlStyles.UserPaint,true);}
    protected override void OnMouseEnter(EventArgs e){hover=true;Invalidate();base.OnMouseEnter(e);}
    protected override void OnMouseLeave(EventArgs e){hover=false;down=false;Invalidate();base.OnMouseLeave(e);}
    protected override void OnMouseDown(MouseEventArgs e){down=true;Invalidate();base.OnMouseDown(e);}
    protected override void OnMouseUp(MouseEventArgs e){down=false;Invalidate();base.OnMouseUp(e);}
    protected override void OnPaint(PaintEventArgs e){
        var g=e.Graphics;g.SmoothingMode=SmoothingMode.AntiAlias;g.Clear(Parent==null?Look.Bg:Parent.BackColor);
        var fill=Primary?(down?Color.FromArgb(166,213,73):hover?Color.FromArgb(218,255,142):Look.Lime):(Nav?(Active?Color.FromArgb(44,52,36):hover?Color.FromArgb(31,35,40):Look.Side):hover?Color.FromArgb(46,51,58):Color.FromArgb(35,39,45));
        using(var p=Look.Round(new Rectangle(1,1,Width-3,Height-3),9))using(var b=new SolidBrush(fill))using(var pen=new Pen(Nav?(Active?Color.FromArgb(74,89,47):fill):Primary?fill:Look.Border)){g.FillPath(b,p);g.DrawPath(pen,p);}
        if(Nav&&Active){using(var b=new SolidBrush(Look.Lime))g.FillRectangle(b,0,10,3,Height-20);}
        var r=Nav?new Rectangle(15,0,Width-24,Height):ClientRectangle;
        TextRenderer.DrawText(g,Text,Font,r,Enabled?(Primary?Look.Bg:Nav&&Active?Look.Lime:Look.Ink):Look.Dim,TextFormatFlags.VerticalCenter|TextFormatFlags.EndEllipsis|(Nav?TextFormatFlags.Left:TextFormatFlags.HorizontalCenter));
        if(Focused&&ShowFocusCues)ControlPaint.DrawFocusRectangle(g,new Rectangle(4,4,Width-8,Height-8));
    }
}
sealed class Toggle:CheckBox{
    public Toggle(){Appearance=Appearance.Button;FlatStyle=FlatStyle.Flat;FlatAppearance.BorderSize=0;DoubleBuffered=true;Cursor=Cursors.Hand;AccessibleRole=AccessibleRole.CheckButton;SetStyle(ControlStyles.UserPaint|ControlStyles.ResizeRedraw,true);}
    protected override void OnCheckedChanged(EventArgs e){Invalidate();base.OnCheckedChanged(e);}
    protected override void OnPaint(PaintEventArgs e){
       var g=e.Graphics;g.Clear(Parent.BackColor);g.SmoothingMode=SmoothingMode.AntiAlias;int y=(Height-22)/2;
       using(var p=Look.Round(new Rectangle(0,y,41,22),11))using(var b=new SolidBrush(Checked?Look.Lime:Color.FromArgb(63,68,77)))g.FillPath(b,p);
       using(var b=new SolidBrush(Checked?Look.Bg:Look.Ink))g.FillEllipse(b,Checked?22:3,y+3,16,16);
       if(Width>51&&!string.IsNullOrEmpty(Text))TextRenderer.DrawText(g,Text,Font,new Rectangle(51,0,Width-51,Height),Look.Ink,TextFormatFlags.Left|TextFormatFlags.VerticalCenter|TextFormatFlags.EndEllipsis);
       if(Focused&&ShowFocusCues)ControlPaint.DrawFocusRectangle(g,ClientRectangle);
    }
}
sealed class Dashboard : Form {
    readonly Color bg=Look.Bg, panel=Look.Card, panel2=Look.Field, ink=Look.Ink, dim=Look.Dim, green=Look.Lime;
    Label pageTitle,pageDescription,obsSummary,netSummary,phoneSummary; ActionButton navConnections;
    bool previewOnly; bool preferInternet;
    readonly Engine engine=new Engine(); readonly System.Windows.Forms.Timer timer=new System.Windows.Forms.Timer(); NotifyIcon tray;
    Label status,obsState,networkState,link,expiry,devices,feedback; TextBox password; TextBox port; bool portEdited; bool passwordMarker, passwordAvailable; bool captureProtected; bool privacyEnabled=true; ToolStripMenuItem privacyMenu; CheckBox remember,anywhere,privacySwitch;
    ActionButton address; readonly List<string> addressUrls=new List<string>(); PictureBox qr; Button connect;
    Panel view,connections,summaryCard,obsCard,networkCard,pairCard,qrFrame,headerPanel,footerPanel;
    readonly Dictionary<Control,Rectangle> originalBounds=new Dictionary<Control,Rectangle>(); readonly Dictionary<Panel,int> originalWidths=new Dictionary<Panel,int>(); bool layoutBusy; bool busy=false,rendering=false,quitting=false; string lastQr="",lastLinks="",selected="";
    Dictionary<string,object> latest=new Dictionary<string,object>(); string root=AppDomain.CurrentDomain.BaseDirectory;
    static object Get(Dictionary<string,object>d,string key){object v;return d.TryGetValue(key,out v)?v:null;}
    static string S(Dictionary<string,object>d,string k){return Convert.ToString(Get(d,k))??"";}
    static bool B(Dictionary<string,object>d,string k){return object.Equals(Get(d,k),true);}
    Label MakeLabel(string value,int size,Color color,FontStyle style=FontStyle.Regular){return new Label{Text=value,AutoSize=false,ForeColor=color,Font=new Font("Segoe UI",size,style),BackColor=Color.Transparent,AutoEllipsis=true};}
    void Place(Control owner,Control c,int x,int y,int w,int h){c.SetBounds(x,y,w,h);owner.Controls.Add(c);}
    Button Btn(string title,Action action,bool primary=false){var b=new ActionButton{Text=title,Primary=primary};b.Click+=(a,e)=>action();return b;}
    ActionButton Nav(string title, Action action){var b=(ActionButton)Btn(title,action);b.Nav=true;return b;}
    Panel Card(Control owner,int x,int y,int width,int height){var c=new Surface();Place(owner,c,x,y,width,height);return c;}
    Label L(Control owner,string value,int size,Color color,int x,int y,int w,int h,FontStyle style=FontStyle.Regular){var l=MakeLabel(value,size,color,style);Place(owner,l,x,y,w,h);return l;}
    void Rule(Control owner,int x,int y,int w){Place(owner,new Panel{BackColor=Look.Border},x,y,w,1);}
    PictureBox Brand(){var img=new PictureBox{SizeMode=PictureBoxSizeMode.Zoom};img.Image=Image.FromFile(Path.Combine(root,"branding","OnCue-app-icon.png"));return img;}
    public Dashboard(bool preview=false){
        try{privacyEnabled=!File.Exists(PrivacyPreference());}catch{}
        previewOnly=preview;
        Text="OnCue 4.3.0";Icon=new Icon(Path.Combine(root,"branding","OnCue.ico"));BackColor=bg;ForeColor=ink;Font=new Font("Segoe UI",10);
        ClientSize=new Size(Math.Min(1160,Screen.PrimaryScreen.WorkingArea.Width-30),Math.Min(750,Screen.PrimaryScreen.WorkingArea.Height-50));MinimumSize=new Size(700,540);StartPosition=FormStartPosition.CenterScreen;AutoScaleMode=AutoScaleMode.Dpi;
        DoubleBuffered=true;var side=new Panel{Dock=DockStyle.Left,Width=184,BackColor=Look.Side};
        Controls.Add(side);Place(side,Brand(),16,22,36,36);L(side,"OnCue",20,ink,62,19,114,42,FontStyle.Bold);
        
        navConnections=Nav("Connections",()=>{view.AutoScrollPosition=Point.Empty;});Place(side,navConnections,10,91,164,44);
        var footer=new Panel{Dock=DockStyle.Bottom,Height=98,BackColor=Look.Side};side.Controls.Add(footer);Rule(footer,18,0,148);
        L(footer,"OnCue 4.3",11,ink,18,20,148,26,FontStyle.Bold);L(footer,"Free for creators",9,dim,18,48,148,25);
        var main=new Panel{Dock=DockStyle.Fill,BackColor=bg,Padding=new Padding(21,20,21,12)};Controls.Add(main);main.BringToFront();
        var top=new Panel{Dock=DockStyle.Top,Height=78};headerPanel=top;main.Controls.Add(top);
        pageTitle=L(top,"Connections",25,ink,0,0,510,45,FontStyle.Bold);
        pageDescription=L(top,"Connect OBS and choose how your phone connects.",10,dim,1,44,610,28);
        status=L(top,"Starting service",10,green,660,17,213,33,FontStyle.Bold);status.TextAlign=ContentAlignment.MiddleRight;status.AccessibleName="Stream capture privacy status";
        privacySwitch=new Toggle{Checked=privacyEnabled,AccessibleName="Stream capture privacy",AccessibleDescription="Hide OnCue from supported Windows screen capture."};Place(top,privacySwitch,827,17,43,33);privacySwitch.CheckedChanged+=(o,e)=>{if(!rendering)SetPrivacy(privacySwitch.Checked);};
        var bottom=new Panel{Dock=DockStyle.Bottom,Height=34};footerPanel=bottom;main.Controls.Add(bottom);Rule(bottom,0,0,880);feedback=L(bottom,"OnCue keeps running in the system tray.",9,dim,0,8,850,26);
        view=new Panel{Dock=DockStyle.Fill,AutoScroll=true};main.Controls.Add(view);view.BringToFront();
        connections=new Panel{Size=new Size(880,551),BackColor=bg};view.Controls.Add(connections);
        var summary=Card(connections,0,0,880,80);summaryCard=summary;
        L(summary,"OBS STUDIO",9,dim,20,12,250,21,FontStyle.Bold);obsSummary=L(summary,"Connecting",16,ink,20,33,252,33,FontStyle.Bold);
        Place(summary,new Panel{BackColor=Look.Border},289,15,1,50);
        L(summary,"CONNECTION",9,dim,310,12,250,21,FontStyle.Bold);netSummary=L(summary,"Local",16,ink,310,33,246,33,FontStyle.Bold);
        Place(summary,new Panel{BackColor=Look.Border},581,15,1,50);
        L(summary,"PAIRED DEVICES",9,dim,602,12,250,21,FontStyle.Bold);phoneSummary=L(summary,"0 phones",16,ink,602,33,251,33,FontStyle.Bold);
        var left=Card(connections,0,96,430,252);obsCard=left;
        L(left,"OBS Studio",19,ink,20,17,390,32,FontStyle.Bold);
        obsState=L(left,"Waiting for OBS connection",10,dim,21,54,390,33);
        Rule(left,20,91,390);
        L(left,"Port",10,dim,20,105,98,22);L(left,"WebSocket password",10,dim,128,105,270,22);
        port=new TextBox{Text="4455",MaxLength=5,BackColor=panel2,ForeColor=ink,BorderStyle=BorderStyle.FixedSingle,Font=new Font("Segoe UI",12)};Place(left,port,20,132,96,31);port.KeyPress+=(o,e)=>{if(!char.IsControl(e.KeyChar)&&!char.IsDigit(e.KeyChar))e.Handled=true;};port.TextChanged+=(o,e)=>{if(!rendering)portEdited=true;};
        password=new TextBox{UseSystemPasswordChar=true,BackColor=panel2,ForeColor=ink,BorderStyle=BorderStyle.FixedSingle,Font=new Font("Segoe UI",12)};Place(left,password,128,132,282,31);password.AccessibleName="OBS WebSocket password (masked)";
        password.Enter+=(o,e)=>{if(passwordMarker){passwordMarker=false;password.Clear();}};password.Leave+=(o,e)=>RefreshPasswordMarker(true);
        remember=new CheckBox{Text="Remember password on this PC",Checked=true,ForeColor=dim};Place(left,remember,20,166,388,25);
        connect=Btn("Connect OBS",()=>{int value;if(!int.TryParse(port.Text,out value)||value<1||value>65535){feedback.Text="Enter a port from 1 to 65535.";port.Focus();return;}Act("connect",new{port=value,password=passwordMarker?"":password.Text,reuse=passwordMarker,remember=remember.Checked},true);},true);Place(left,connect,20,202,251,36);
        Place(left,Btn("Disconnect",()=>Act("clear",null)),280,202,130,36);
        var net=Card(connections,0,364,430,184);networkCard=net;
        L(net,"Network access",19,ink,20,17,391,32,FontStyle.Bold);
        L(net,"Local Wi-Fi and LAN are always available.",10,dim,21,54,389,27);
        anywhere=new Toggle{AccessibleName="Anywhere via mobile data",AccessibleDescription="Turn Internet mode on or off.",ForeColor=ink};Place(net,anywhere,21,89,43,33);
        L(net,"Anywhere via mobile data",11,ink,75,91,335,30,FontStyle.Bold);
        anywhere.CheckedChanged+=(o,e)=>{if(!rendering){preferInternet=anywhere.Checked;Act("mode",new{on=anywhere.Checked});}};
        networkState=L(net,"Internet mode off",10,dim,21,130,386,44);
        var right=Card(connections,446,96,434,452);pairCard=right;
        L(right,"Pair phone",19,ink,20,17,390,32,FontStyle.Bold);
        L(right,"Scan once. Reconnect from your saved PC.",10,dim,20,53,390,27);
        address=(ActionButton)Btn("Choose a network",()=>ChooseAddress());Place(right,address,20,90,394,34);
        var frame=new Surface{BackColor=Color.White,Line=Color.FromArgb(200,246,106),Radius=12};qrFrame=frame;Place(right,frame,103,134,228,218);qr=new PictureBox{BackColor=Color.White,SizeMode=PictureBoxSizeMode.CenterImage};Place(frame,qr,9,4,210,210);
        qr.Paint+=(o,e)=>{if(qr.Image==null){using(var f=new Font("Segoe UI",10))TextRenderer.DrawText(e.Graphics,"Waiting for QR code",f,qr.ClientRectangle,Color.FromArgb(75,80,88),TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter|TextFormatFlags.WordBreak);}};
        link=L(right,"Waiting for network",9,dim,20,354,394,24);link.TextAlign=ContentAlignment.MiddleCenter;
        expiry=L(right,"Local pairing PIN",12,green,20,378,394,28,FontStyle.Bold);expiry.TextAlign=ContentAlignment.MiddleCenter;
        Place(right,Btn("Refresh QR",()=>{lastQr="";Act("code",null);}),20,406,189,34);
        Place(right,Btn("Unpair devices",()=>{if(MessageBox.Show("Disconnect all paired devices?","OnCue",MessageBoxButtons.YesNo)==DialogResult.Yes)Act("reset",null);}),225,406,189,34);
        devices=phoneSummary;
        foreach(var panelToCapture in new[]{connections})foreach(Control child in panelToCapture.Controls)if(child is Panel)CaptureCard((Panel)child);
        view.Resize+=(o,e)=>LayoutPages();headerPanel.Resize+=(o,e)=>LayoutPages();
        LayoutPages();
        navConnections.Active=true;navConnections.Invalidate();
        
        if(!previewOnly){
            tray=new NotifyIcon{Icon=Icon,Text="OnCue 4.3.0",Visible=true};var menu=new ContextMenuStrip();menu.Items.Add("Open OnCue",null,(o,e)=>Restore());privacyMenu=new ToolStripMenuItem("Stream privacy (hide OnCue from capture)"){Checked=privacyEnabled,CheckOnClick=true};privacyMenu.Click+=(o,e)=>SetPrivacy(privacyMenu.Checked);menu.Items.Add(privacyMenu);menu.Items.Add("Quit OnCue",null,(o,e)=>Quit());tray.ContextMenuStrip=menu;tray.DoubleClick+=(o,e)=>Restore();
            FormClosing+=(o,e)=>{if(!quitting&&e.CloseReason==CloseReason.UserClosing){e.Cancel=true;Hide();tray.ShowBalloonTip(1200,"OnCue","Running in the system tray.",ToolTipIcon.Info);}else{timer.Stop();tray.Visible=false;tray.Dispose();engine.Dispose();}};
            Shown+=(o,e)=>{timer.Interval=1700;timer.Tick+=(a,b)=>{timer.Interval=Visible&&WindowState!=FormWindowState.Minimized?1700:6000;RefreshNow();};timer.Start();RefreshNow();};
        }
    }
    void CaptureCard(Panel card){originalWidths[card]=card.Width;foreach(Control c in card.Controls)originalBounds[c]=c.Bounds;}
    void FitCard(Panel card,int x,int y,int width,int height){
        card.SuspendLayout();card.SetBounds(x,y,width,height);int baseline=originalWidths[card];float scale=width/(float)baseline;
        foreach(Control c in card.Controls){
            Rectangle b;if(!originalBounds.TryGetValue(c,out b))continue;
            if(c==qrFrame){c.Left=(width-c.Width)/2;continue;}
            if(c is Toggle&&b.Width<=45){c.SetBounds((int)Math.Round(b.X*scale),b.Y,43,b.Height);continue;}
            int left=(int)Math.Round(b.X*scale),right=(int)Math.Round(b.Right*scale);
            if(card==networkCard&&b.X==75&&b.Y==91)left=Math.Max(left,(int)Math.Round(21*scale)+53);
            int h=b.Height;
            c.SetBounds(left,b.Y,Math.Max(1,right-left),h);
        }
        card.ResumeLayout(false);
    }
    void LayoutPages(){
        if(layoutBusy||view==null||summaryCard==null||originalWidths.Count==0)return;
        layoutBusy=true;
        try{
            view.SuspendLayout();
            // Keep 18 pixels for a vertical scrollbar; never require horizontal scrolling.
            int available=Math.Max(340,view.ClientSize.Width-20),w=Math.Min(1040,available),g=14;
            int x=Math.Max(0,(available-w)/2);
            bool columns=w>=860;
            connections.Location=new Point(x,0);summaryCard.SuspendLayout();
            FitCard(summaryCard,0,0,w,80);summaryCard.ResumeLayout(false);
            if(columns){int half=(w-g)/2;FitCard(obsCard,0,94,half,252);FitCard(networkCard,0,360,half,184);FitCard(pairCard,half+g,94,w-half-g,452);connections.Size=new Size(w,550);}
            else{FitCard(obsCard,0,94,w,252);FitCard(pairCard,0,360,w,452);FitCard(networkCard,0,826,w,184);connections.Size=new Size(w,1014);}
            if(headerPanel!=null){int hw=headerPanel.ClientSize.Width;privacySwitch.SetBounds(Math.Max(0,hw-43),10,43,34);status.SetBounds(Math.Max(0,hw-190),10,140,34);pageTitle.SetBounds(0,0,Math.Max(120,hw-197),45);pageDescription.Width=Math.Max(120,hw);}
            if(footerPanel!=null)feedback.Width=Math.Max(100,footerPanel.ClientSize.Width);
            view.ResumeLayout(true);
        }finally{layoutBusy=false;}
    }
    [DllImport("user32.dll",SetLastError=true)] static extern bool SetWindowDisplayAffinity(IntPtr window,uint affinity);
    [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr hwnd,int attr,ref int value,int size);
    static string PrivacyPreference(){return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"OnCue","capture-privacy-off");}
    void RefreshPasswordMarker(bool force=false){if(password==null)return;if(passwordMarker&&!passwordAvailable){passwordMarker=false;password.Clear();}else if(passwordAvailable&&(force||!password.Focused)&&password.Text.Length==0){passwordMarker=true;password.Text=new string('\u2022',8);}}
    void SetPrivacy(bool enabled){privacyEnabled=enabled;bool prev=rendering;rendering=true;try{if(privacySwitch!=null)privacySwitch.Checked=enabled;if(privacyMenu!=null)privacyMenu.Checked=enabled;if(!previewOnly){try{string pref=PrivacyPreference();Directory.CreateDirectory(Path.GetDirectoryName(pref));if(enabled){if(File.Exists(pref))File.Delete(pref);}else File.WriteAllText(pref,"off");}catch{} ApplyPrivacy();}else UpdatePrivacyLabel();}finally{rendering=prev;}}
    void UpdatePrivacyLabel(){if(status==null)return;status.Text=privacyEnabled?((captureProtected||previewOnly)?"Stream privacy":"Not protected"):"Privacy off";status.ForeColor=privacyEnabled&&(captureProtected||previewOnly)?green:dim;}
    void ApplyPrivacy(){if(!IsHandleCreated)return;try{bool ok=SetWindowDisplayAffinity(Handle,privacyEnabled?0x11u:0u);captureProtected=ok&&privacyEnabled;}catch{captureProtected=false;}UpdatePrivacyLabel();}
    protected override void OnHandleCreated(EventArgs e){base.OnHandleCreated(e);if(!previewOnly)ApplyPrivacy();try{int enabled=1;if(DwmSetWindowAttribute(Handle,20,ref enabled,4)!=0)DwmSetWindowAttribute(Handle,19,ref enabled,4);}catch{}}
    string AddressLabel(string s){return s.StartsWith("https:")?"Anywhere  /  Mobile data":s.Length>0?"Local  /  "+s.Replace("http://",""):"Choose a network";}
    void ChooseAddress(){
        if(addressUrls.Count==0){feedback.Text="No network found. Connect this PC to your network.";return;}
        var menu=new ContextMenuStrip{BackColor=Look.Card,ForeColor=Look.Ink,ShowImageMargin=false,Font=new Font("Segoe UI",10)};
        foreach(string url in addressUrls){string value=url;var item=new ToolStripMenuItem(AddressLabel(value)){Checked=selected==value,ForeColor=Look.Ink};item.Click+=(o,e)=>{selected=value;address.Text=AddressLabel(value)+"  ▾";lastQr="";if(qr.Image!=null){qr.Image.Dispose();qr.Image=null;}Render(latest);RefreshNow();};menu.Items.Add(item);}
        menu.Closed+=(o,e)=>menu.Dispose();menu.Show(address,new Point(0,address.Height));
    }
    public void Preview(string path,int page){
        if(page>=10){ClientSize=new Size(800,590);page-=10;}
        var sample=new Dictionary<string,object>{{"version","31.0.0"},{"links",new object[]{new Dictionary<string,object>{{"address","http://192.168.1.24:8787"}}}},{"port",4455},{"configured",true},{"saved",true},{"code","123456"},{"internetEnabled",false},{"internetStatus","Internet mode off"},{"devices",1},{"seconds",232},{"youtube",new Dictionary<string,object>{{"signed",true},{"channel","Your YouTube channel"},{"allow",true}}}};
        Render(sample);
        if(page==0){var matrix=new List<string>{"11111110000001100110011001110101101111111","10000010011100111011101110111011001000001","10111010110001101110111011101111101011101","10111010010111111111111111111111101011101","10111010001110101010101011101010101011101","10000010000111011101110111011111101000001","11111110101010101010101010101010101111111","00000000111101110111011101110101000000000","11101111100100001000100011001110011000100","11000101101001011101110111101110011100010","01010011000100100010001000101010110000110","01000100101111110111011101110110111100011","00101011000010101010101010101011110111010","01011001110111111111111111111011110101001","01111111101110111011101111111111110111111","11100100001011101110111011001100111101010","11110011010110011001100111110111101101111","00110100011110011001100110101010001101000","10010111000111000100010001000100001110101","11101001111010010001000100000001000111000","00011011010100000000000000000000001011001","00001101111101010101010100010001000010101","01011111001000100010001000000010001000011","01111000001101110111011101110101000010110","10000011010000001000100010001110001100100","01110000101101011101110111000110001101110","00100010011000100010001000100010110110010","00010101001101110111011101101110111101011","01111111011010101010101010111011110110010","01000000101111111111111111111111110101011","10001011011110111011101110111101111111111","01011000001011101110111011101110111101001","10100011010110011001100110011111111111110","00000000110110011001100110000011100010100","11111110111111000100010001000101101011001","10000010111010010001000100001001100011000","10111010110100000000000000000000111110001","10111010001101010101010101010001010010101","10111010100000100010001000100010010010001","10000010101101110111011101110100010010110","11111110110010101000100010000110111100111"};PaintQR(new Dictionary<string,object>{{"matrix",matrix}});expiry.Text="Sample PIN  123456  |  3:52";}
        StartPosition=FormStartPosition.Manual;Location=new Point(-20000,-20000);ShowInTaskbar=false;Show();Application.DoEvents();PerformLayout();LayoutPages();Refresh();Application.DoEvents();using(var b=new Bitmap(Width,Height)){DrawToBitmap(b,new Rectangle(0,0,Width,Height));b.Save(path,System.Drawing.Imaging.ImageFormat.Png);}
    }
    public void RestoreWindow(){Restore();}
    public void QuitWindow(){Quit();}
    void Restore(){Show();WindowState=FormWindowState.Normal;Activate();timer.Interval=1700;RefreshNow();}
    void Quit(){quitting=true;Close();}
    async void Act(string action,object data,bool clearPass=false){for(int i=0;busy&&!quitting&&i<120;i++)await Task.Delay(100);if(busy||quitting)return;busy=true;feedback.Text="Working...";try{var r=await Task.Run(()=>engine.Call(action,data));if(clearPass){passwordMarker=false;password.Clear();portEdited=false;}Render(r);feedback.Text="OnCue keeps running in the system tray.";}catch(Exception e){feedback.Text=e.Message;MessageBox.Show(e.Message,"OnCue");}finally{busy=false;}}
    async void RefreshNow(){
        if(busy||quitting)return;busy=true;
        try{var d=await Task.Run(()=>{engine.Ensure();return engine.Call("info",null);});if(Visible&&WindowState!=FormWindowState.Minimized)Render(d);
        }catch(Exception e){obsSummary.Text="Reconnecting";obsSummary.ForeColor=dim;feedback.Text=e.Message;}finally{busy=false;}
    }
    void PaintQR(Dictionary<string,object> result){
        var rows=Get(result,"matrix") as IList;if(rows==null)return;int n=rows.Count,k=Math.Max(1,Math.Min(qr.Width,qr.Height)/(n+8));var bitmap=new Bitmap((n+8)*k,(n+8)*k);
        using(var g=Graphics.FromImage(bitmap)){g.Clear(Color.White);for(int y=0;y<n;y++){string row=Convert.ToString(rows[y]);for(int x=0;x<n;x++)if(row[x]=='1')g.FillRectangle(Brushes.Black,(x+4)*k,(y+4)*k,k,k);}}
        var old=qr.Image;qr.Image=bitmap;if(old!=null)old.Dispose();
    }
    void Render(Dictionary<string,object>d){
        if(!d.ContainsKey("links"))return;if(!latest.ContainsKey("links")&&B(d,"internetEnabled"))preferInternet=true;latest=d;rendering=true;
        try{
            UpdatePrivacyLabel();if(feedback.Text.StartsWith("Starting")||feedback.Text.Contains("reconnect")||feedback.Text.Contains("connection"))feedback.Text="OnCue keeps running in the system tray.";obsSummary.Text=string.IsNullOrEmpty(S(d,"version"))?"Offline":"Connected";obsSummary.ForeColor=string.IsNullOrEmpty(S(d,"version"))?dim:green;obsState.Text=string.IsNullOrEmpty(S(d,"version"))?(string.IsNullOrEmpty(S(d,"err"))?"Disconnected. Enter your OBS password.":S(d,"err")):"Connected to OBS "+S(d,"version");
            obsState.ForeColor=string.IsNullOrEmpty(S(d,"version"))?dim:green;
            if(!port.Focused&&!portEdited&&Get(d,"port")!=null)port.Text=S(d,"port");
            passwordAvailable=B(d,"configured")||B(d,"saved");RefreshPasswordMarker();
            anywhere.Checked=B(d,"internetEnabled");networkState.Text=S(d,"internetStatus");netSummary.Text=anywhere.Checked?(S(d,"internetStatus")=="Online"?"Anywhere":"Internet on"):"Local";
            var list=Get(d,"links") as IList;var urls=new List<string>();if(list!=null)foreach(var item in list){var a=item as Dictionary<string,object>;if(a!=null)urls.Add(S(a,"address"));}
            string signature=string.Join("|",urls);if(signature!=lastLinks){lastLinks=signature;addressUrls.Clear();addressUrls.AddRange(urls);if(!urls.Contains(selected)){selected=urls.Count>0?urls[0]:"";if(qr.Image!=null){qr.Image.Dispose();qr.Image=null;}}address.Text=AddressLabel(selected)+"  ▾";lastQr="";}if(preferInternet){var onlineUrl=urls.Find(u=>u.StartsWith("https:"));if(onlineUrl!=null){selected=onlineUrl;preferInternet=false;address.Text=AddressLabel(selected)+"  ▾";lastQr="";}}
            link.Text=selected==""?"Finding network...":selected;
            var matrices=Get(d,"matrices") as Dictionary<string,object>;var payload=matrices==null?null:Get(matrices,selected) as Dictionary<string,object>;
            if(payload!=null){string key=selected+"|"+S(payload,"token");if(key!=lastQr){PaintQR(payload);lastQr=key;}}
            else if(!previewOnly&&qr.Image!=null){qr.Image.Dispose();qr.Image=null;lastQr="";}
            bool online=selected.StartsWith("https:");int secs=Convert.ToInt32(Get(d,online?"internetTime":"seconds")??0);
            expiry.Text=selected==""?"Connect to a network":(secs>0?(online?"Internet - scan QR":"Local PIN  "+S(d,"code"))+"  |  "+(secs/60)+":"+(secs%60).ToString("00"):"Refreshing QR...");
            devices.Text=S(d,"devices")+(S(d,"devices")=="1"?" phone":" phones");
        }finally{rendering=false;}
    }
}
sealed class SplashWindow : Form {
    internal const int CanvasWidth=480, CanvasHeight=300;
    internal const double AnimationMs=430, HoldMs=90;
    readonly Image mark, word;
    readonly bool motion;
    readonly Stopwatch clock=new Stopwatch();
    readonly System.Windows.Forms.Timer frames=new System.Windows.Forms.Timer{Interval=33};
    bool finished, framesDisposed;
    public SplashWindow(Image mark,Image word,bool motion){
        this.mark=mark;this.word=word;this.motion=motion;
        FormBorderStyle=FormBorderStyle.None;AutoScaleMode=AutoScaleMode.None;
        ClientSize=new Size(CanvasWidth,CanvasHeight);
        StartPosition=FormStartPosition.CenterScreen;BackColor=Look.Bg;
        ShowInTaskbar=false;
        SetStyle(ControlStyles.UserPaint|ControlStyles.AllPaintingInWmPaint|ControlStyles.OptimizedDoubleBuffer|ControlStyles.Opaque,true);
        UpdateStyles();
        frames.Tick+=TickFrame;
    }
    protected override void OnShown(EventArgs e){
        base.OnShown(e);
        clock.Start();frames.Start();Invalidate();
    }
    void TickFrame(object sender,EventArgs e){
        if(finished)return;
        if(clock.Elapsed.TotalMilliseconds>=(motion?AnimationMs+HoldMs:140)){
            finished=true;frames.Stop();Close();return;
        }
        Invalidate();
    }
    protected override void OnPaintBackground(PaintEventArgs e){
        // RenderFrame paints every pixel into the back buffer.
    }
    protected override void OnPaint(PaintEventArgs e){
        RenderFrame(e.Graphics,ClientRectangle,mark,word,motion,clock.Elapsed.TotalMilliseconds);
    }
    protected override void Dispose(bool disposing){
        if(disposing&&!framesDisposed){framesDisposed=true;frames.Stop();frames.Dispose();}
        base.Dispose(disposing);
    }
    static double Clamp(double value){return Math.Max(0,Math.Min(1,value));}
    internal static void RenderFrame(Graphics g,Rectangle bounds,Image mark,Image word,bool motion,double elapsedMs){
        if(bounds.Width<=0||bounds.Height<=0)return;
        GraphicsState state=g.Save();
        try{
            g.TranslateTransform(bounds.Left,bounds.Top);
            g.ScaleTransform(bounds.Width/(float)CanvasWidth,bounds.Height/(float)CanvasHeight);
            g.SmoothingMode=SmoothingMode.AntiAlias;
            g.InterpolationMode=InterpolationMode.HighQualityBilinear;
            g.PixelOffsetMode=PixelOffsetMode.HighQuality;
            double q=motion?Clamp(elapsedMs/AnimationMs):1;
            double ease=q*q*(3-2*q);
            float size=(float)(92+12*ease);
            g.Clear(Look.Bg);
            g.DrawImage(mark,new RectangleF((CanvasWidth-size)/2,96-size/2,size,size));
            g.DrawImage(word,new RectangleF(145,158+(float)(5*(1-ease)),190,58));
            using(var font=new Font("Segoe UI",10))
            using(var ink=new SolidBrush(Color.FromArgb(166,175,186)))
            using(var sf=new StringFormat{Alignment=StringAlignment.Center})
                g.DrawString("Starting OnCue",font,ink,new RectangleF(0,228,CanvasWidth,24),sf);
            using(var track=new SolidBrush(Color.FromArgb(62,72,62)))g.FillRectangle(track,180,264,120,3);
            using(var accent=new SolidBrush(Color.FromArgb(200,246,106)))g.FillRectangle(accent,180,264,(float)(12+108*ease),3);
        }finally{g.Restore(state);}
    }
}
static class Program{
 static void ShowSplash(string preview){
      using(var mark=Image.FromFile(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"branding","OnCue-app-icon.png")))
      using(var word=Image.FromFile(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"branding","OnCue-logo.png"))){
        if(preview!=null){
            // Deterministic preview: render a fully completed frame without a visible window.
            using(var bmp=new Bitmap(SplashWindow.CanvasWidth,SplashWindow.CanvasHeight))
            using(var graphics=Graphics.FromImage(bmp)){
                SplashWindow.RenderFrame(graphics,new Rectangle(0,0,bmp.Width,bmp.Height),mark,word,false,SplashWindow.AnimationMs);
                bmp.Save(preview,System.Drawing.Imaging.ImageFormat.Png);
            }
            return;
        }
        using(var splash=new SplashWindow(mark,word,SystemInformation.IsMenuAnimationEnabled))
            splash.ShowDialog();
      }
 }
 [STAThread] static int Main(string[] args){
    if(args.Length==2&&args[0]=="--splash-preview"){
      Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);ShowSplash(args[1]);return File.Exists(args[1])?0:1;
    }
    if(args.Length==3&&args[0]=="--preview"){
       Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
       using(var f=new Dashboard(true)){f.Preview(args[1],int.Parse(args[2]));}return 0;
    }
    if(args.Length==2&&args[0]=="--smoke"){
        string report=args[1];
        try{
            Environment.SetEnvironmentVariable("ONCUE_MEMORY_ONLY","1");Environment.SetEnvironmentVariable("ONCUE_DESKTOP_TEST","1");
            var blocker=new System.Net.Sockets.TcpListener(IPAddress.Loopback,0);blocker.Start();
            int blocked=((IPEndPoint)blocker.LocalEndpoint).Port;
            Environment.SetEnvironmentVariable("ONCUE_PORT",blocked.ToString());
            Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
            try{using(var e=new Engine()){e.Ensure();Dictionary<string,object>d=null;for(int i=0;i<40;i++){try{d=e.Call("info",null);break;}catch{Thread.Sleep(100);}}if(d==null)throw new Exception("Backend failed to start");if(Convert.ToInt32(d["servicePort"])==blocked)throw new Exception("Port fallback failed");e.Call("code",null);}}
            finally{blocker.Stop();}
            File.WriteAllText(report,"PASS: native Windows launcher started with a deliberately occupied preferred port; selected a free port, authenticated and shut down its own engine.");
            return 0;
        }catch(Exception e){File.WriteAllText(report,e.ToString());return 1;}
    }
    bool first;using(var m=new Mutex(true,"Local\\OnCueCreator3",out first)){
      if(!first){for(int i=0;i<15;i++){try{using(var evt=EventWaitHandle.OpenExisting("Local\\OnCueRestore3"))evt.Set();break;}catch{Thread.Sleep(100);}}return 0;}
      Application.EnableVisualStyles();Application.SetCompatibleTextRenderingDefault(false);
      ShowSplash(null);
      using(var restoreEvent=new EventWaitHandle(false,EventResetMode.AutoReset,"Local\\OnCueRestore3"))
      using(var quitEvent=new EventWaitHandle(false,EventResetMode.AutoReset,"Local\\OnCueQuit3"))
      using(var dash=new Dashboard()){var reg=ThreadPool.RegisterWaitForSingleObject(restoreEvent,(o,t)=>{try{dash.BeginInvoke((Action)(()=>dash.RestoreWindow()));}catch{}},null,-1,false);var quitReg=ThreadPool.RegisterWaitForSingleObject(quitEvent,(o,t)=>{try{dash.BeginInvoke((Action)(()=>dash.QuitWindow()));}catch{}},null,-1,false);try{Application.Run(dash);}finally{reg.Unregister(null);quitReg.Unregister(null);}}return 0;
    }
 }
}
