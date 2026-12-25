using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows;
using System.Windows.Automation;
using Accessibility;
using System.Web.Script.Serialization;

[assembly:System.Reflection.AssemblyTitle("OnCue OBS Broadcast Bridge")]
[assembly:System.Reflection.AssemblyFileVersion("3.6.3.0")]

internal static class BroadcastBridge
{
    const string MainId="OBSApp.OBSBasic";
    const string DialogId="OBSApp.OBSYoutubeActions";
    const string ButtonId="OBSApp.OBSBasic.controlsDock.OBSBasicControls.controlsFrame.broadcastButton";

    [StructLayout(LayoutKind.Sequential)] struct NativePoint {public int X,Y; public NativePoint(int x,int y){X=x;Y=y;}}
    [DllImport("oleacc.dll")] static extern int AccessibleObjectFromPoint(NativePoint p,[MarshalAs(UnmanagedType.Interface)] out IAccessible accessible,[MarshalAs(UnmanagedType.Struct)] out object child);

    static bool IsDialog(string id,string name){return id==DialogId || (name??"").StartsWith("YouTube Broadcast Setup",StringComparison.OrdinalIgnoreCase);}
    static bool IsButton(string id,string name){return id==ButtonId || (!String.IsNullOrEmpty(id)&&id.IndexOf(".controlsDock.",StringComparison.Ordinal)>=0&&id.EndsWith(".broadcastButton",StringComparison.Ordinal));}
    static int Finish(int n,string code){Console.WriteLine(code);return n;}

    static List<AutomationElement> Roots(Process p){
        var roots=new List<AutomationElement>();
        try{
            var children=AutomationElement.RootElement.FindAll(TreeScope.Children,new PropertyCondition(AutomationElement.ProcessIdProperty,p.Id));
            foreach(AutomationElement e in children)roots.Add(e);
        }catch{}
        try{p.Refresh();if(p.MainWindowHandle!=IntPtr.Zero){var e=AutomationElement.FromHandle(p.MainWindowHandle);if(e!=null&&e.Current.ProcessId==p.Id)roots.Add(e);}}catch{}
        return roots;
    }
    static bool DialogVisible(Process p){
        foreach(var r in Roots(p)){
            try{
                if(IsDialog(r.Current.AutomationId,r.Current.Name)&&!r.Current.IsOffscreen)return true;
                var dialog=r.FindFirst(TreeScope.Descendants,new PropertyCondition(AutomationElement.AutomationIdProperty,DialogId));
                if(dialog!=null&&dialog.Current.ProcessId==p.Id&&!dialog.Current.IsOffscreen)return true;
                var windows=r.FindAll(TreeScope.Descendants,new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Window));
                foreach(AutomationElement w in windows)if(w.Current.ProcessId==p.Id&&IsDialog(w.Current.AutomationId,w.Current.Name)&&!w.Current.IsOffscreen)return true;
            }catch{}
        }
        return false;
    }
    static AutomationElement FindButton(Process p){
        foreach(var root in Roots(p)){
            try{
                var exact=root.FindFirst(TreeScope.Descendants,new PropertyCondition(AutomationElement.AutomationIdProperty,ButtonId));
                if(ValidButton(exact,p.Id))return exact;
                var buttons=root.FindAll(TreeScope.Descendants,new PropertyCondition(AutomationElement.ControlTypeProperty,ControlType.Button));
                foreach(AutomationElement b in buttons)if(ValidButton(b,p.Id))return b;
            }catch{}
        }
        return null;
    }
    static bool ValidButton(AutomationElement b,int process){
        if(b==null)return false;
        try{return b.Current.ProcessId==process && b.Current.ControlType==ControlType.Button &&
            b.Current.IsEnabled && !b.Current.IsOffscreen && IsButton(b.Current.AutomationId,b.Current.Name);}
        catch{return false;}
    }
    static bool InvokeExact(AutomationElement b,int pid){
        if(!ValidButton(b,pid))return false;
        object pattern;
        if(b.TryGetCurrentPattern(InvokePattern.Pattern,out pattern)){
            ((InvokePattern)pattern).Invoke();return true;
        }
        // The Qt control can expose a legacy accessible action rather than UIA Invoke.
        // Only use it if the precise same OBS broadcast button is under its own clickable point.
        Point pt;
        if(!b.TryGetClickablePoint(out pt))return false;
        var at=AutomationElement.FromPoint(pt);
        if(!ValidButton(at,pid))return false;
        IAccessible accessible;object child;
        if(AccessibleObjectFromPoint(new NativePoint((int)pt.X,(int)pt.Y),out accessible,out child)!=0||accessible==null)return false;
        string n=accessible.get_accName(child);object role=accessible.get_accRole(child);
        if(String.IsNullOrEmpty(n)||!String.Equals(n,b.Current.Name,StringComparison.OrdinalIgnoreCase)||!(role is int)||(int)role!=43)return false;
        accessible.accDoDefaultAction(child);
        return true;
    }
    static int Open(){
        int session=Process.GetCurrentProcess().SessionId;
        var processes=new List<Process>();
        foreach(Process p in Process.GetProcessesByName("obs64")){
            try{if(p.SessionId==session&&!p.HasExited)processes.Add(p);}catch{}
        }
        if(processes.Count==0)return Finish(2,"OBS_NOT_FOUND");
        if(processes.Count!=1)return Finish(3,"OBS_MULTIPLE");
        Process obs=processes[0];
        if(DialogVisible(obs))return Finish(0,"ONCUE_ALREADY_OPEN");
        var button=FindButton(obs);
        if(button==null)return Finish(4,"OBS_BROADCAST_BUTTON_NOT_FOUND");
        bool completed=false,invoked=false;
        var worker=new Thread(delegate(){
            try{invoked=InvokeExact(button,obs.Id);}catch{}finally{Volatile.Write(ref completed,true);}
        });
        worker.IsBackground=true;worker.SetApartmentState(ApartmentState.MTA);
        worker.Start();
        var timer=Stopwatch.StartNew();
        while(timer.ElapsedMilliseconds<9500){
            if(DialogVisible(obs))return Finish(0,"ONCUE_OPEN_OK");
            if(Volatile.Read(ref completed)&&!invoked)return Finish(5,"OBS_BUTTON_ACTION_UNAVAILABLE");
            Thread.Sleep(180);
        }
        return Finish(6,"OBS_DIALOG_NOT_CONFIRMED");
    }
    const string FormPrefix=DialogId+".tabWidget.qt_tabwidget_stackedwidget.ytEventCreate.scrollArea_2.qt_scrollarea_viewport.scrollAreaWidgetContents_3.";
    static readonly Dictionary<string,string> Fields=new Dictionary<string,string>{
        {"title","title"},{"description","description"},{"privacy","privacyBox"},{"category","categoryBox"},{"kidsNo","notMakeForKids"},{"kidsYes","yesMakeForKids"},
        {"remember","checkRememberSettings"},{"dvr","checkDVR"},{"video360","check360Video"},{"schedule","checkScheduledLater"},{"latency","latencyBox"},{"thumbnail","selectedFileName"}
    };
    static readonly JavaScriptSerializer Json=new JavaScriptSerializer();
    static bool IsCheck(string k){return k=="remember"||k=="dvr"||k=="video360"||k=="schedule";}
    static bool IsRadio(string k){return k=="kidsNo"||k=="kidsYes";}
    static bool IsText(string k){return k=="title"||k=="description";}
    static bool IsCombo(string k){return k=="privacy"||k=="category"||k=="latency";}
    static AutomationElement NativeDialog(){
        var hits=new List<Process>();int session=Process.GetCurrentProcess().SessionId;
        foreach(var p in Process.GetProcessesByName("obs64"))try{if(p.SessionId==session&&!p.HasExited)hits.Add(p);}catch{}
        if(hits.Count!=1)return null;
        foreach(var root in Roots(hits[0]))try{
            if(root.Current.AutomationId==DialogId&&!root.Current.IsOffscreen)return root;
            var e=root.FindFirst(TreeScope.Descendants,new PropertyCondition(AutomationElement.AutomationIdProperty,DialogId));
            if(e!=null&&e.Current.ProcessId==hits[0].Id&&!e.Current.IsOffscreen)return e;
        }catch{}
        return null;
    }
    static AutomationElement Exact(AutomationElement dialog,string id){
        return dialog.FindFirst(TreeScope.Descendants,new PropertyCondition(AutomationElement.AutomationIdProperty,id));
    }
    static AutomationElement Field(AutomationElement dialog,string k){return Exact(dialog,FormPrefix+Fields[k]);}
    static object Pattern(AutomationElement e,AutomationPattern p){object value;return e!=null&&e.TryGetCurrentPattern(p,out value)?value:null;}
    static bool Legacy(AutomationElement e,out IAccessible a,out object child){
        a=null;child=null;if(e==null)return false;
        Point pt;if(!e.TryGetClickablePoint(out pt))return false;
        var hit=AutomationElement.FromPoint(pt);
        if(hit==null||hit.Current.ProcessId!=e.Current.ProcessId||hit.Current.AutomationId!=e.Current.AutomationId)return false;
        return AccessibleObjectFromPoint(new NativePoint((int)pt.X,(int)pt.Y),out a,out child)==0&&a!=null;
    }
    static object ReadField(AutomationElement e,string k){
        if(e==null)return null;
        if(IsCheck(k)){var t=Pattern(e,TogglePattern.Pattern) as TogglePattern;if(t!=null)return t.Current.ToggleState==ToggleState.On;}
        if(IsRadio(k)){var s=Pattern(e,SelectionItemPattern.Pattern) as SelectionItemPattern;if(s!=null)return s.Current.IsSelected;}
        if(IsCombo(k)){var s=Pattern(e,SelectionPattern.Pattern) as SelectionPattern;if(s!=null){var v=s.Current.GetSelection();if(v.Length>0)return v[0].Current.Name;}}
        var value=Pattern(e,ValuePattern.Pattern) as ValuePattern;if(value!=null&&!IsCheck(k)&&!IsRadio(k))return value.Current.Value;
        if(IsText(k)){var t=Pattern(e,TextPattern.Pattern) as TextPattern;if(t!=null)return t.DocumentRange.GetText(-1);}
        if(k=="thumbnail")return e.Current.Name;
        IAccessible a;object c;
        if(Legacy(e,out a,out c)){
            if(IsCheck(k)||IsRadio(k)){var state=a.get_accState(c);if(state is int)return ((int)state&16)!=0;}
            else return a.get_accValue(c);
        }
        return null;
    }
    static bool Editable(AutomationElement e,string k){
        if(e==null||!e.Current.IsEnabled||k=="thumbnail")return false;
        if(IsCheck(k)&&Pattern(e,TogglePattern.Pattern)!=null)return true;
        if(IsRadio(k)&&Pattern(e,SelectionItemPattern.Pattern)!=null)return true;
        var v=Pattern(e,ValuePattern.Pattern) as ValuePattern;if(IsText(k)&&v!=null&&!v.Current.IsReadOnly)return true;
        if(IsCombo(k)&&Pattern(e,ExpandCollapsePattern.Pattern)!=null)return true;
        IAccessible a;object c;
        return (IsCheck(k)||IsRadio(k)||IsText(k))&&Legacy(e,out a,out c);
    }
    static bool EqualValue(object a,object b){
        if(a==null||b==null)return false;
        return String.Equals(Convert.ToString(a).TrimEnd('\r','\n'),Convert.ToString(b).TrimEnd('\r','\n'),StringComparison.Ordinal);
    }
    static void SetField(AutomationElement dialog,string k,object val){
        var e=Field(dialog,k);if(e==null||!Editable(e,k))throw new InvalidOperationException("OBS control is not editable.");
        if(EqualValue(ReadField(e,k),val))return;
        var v=Pattern(e,ValuePattern.Pattern) as ValuePattern;
        if(IsText(k)&&v!=null&&!v.Current.IsReadOnly)v.SetValue((string)val);
        else if(IsCheck(k)&&Pattern(e,TogglePattern.Pattern)!=null)((TogglePattern)Pattern(e,TogglePattern.Pattern)).Toggle();
        else if(IsRadio(k)&&Pattern(e,SelectionItemPattern.Pattern)!=null){if((bool)val)((SelectionItemPattern)Pattern(e,SelectionItemPattern.Pattern)).Select();}
        else if(IsCombo(k)){
            var ex=Pattern(e,ExpandCollapsePattern.Pattern) as ExpandCollapsePattern;
            if(ex==null)throw new InvalidOperationException("OBS selection unavailable.");
            ex.Expand();
            try{
                Thread.Sleep(120);
                var options=e.FindAll(TreeScope.Descendants,new PropertyCondition(AutomationElement.NameProperty,(string)val));
                AutomationElement item=null;
                foreach(AutomationElement option in options)if(option.Current.ProcessId==dialog.Current.ProcessId&&Pattern(option,SelectionItemPattern.Pattern)!=null){item=option;break;}
                if(item==null)throw new InvalidOperationException("Option is not exposed by OBS.");
                ((SelectionItemPattern)Pattern(item,SelectionItemPattern.Pattern)).Select();
            }finally{try{ex.Collapse();}catch{}}
        }else{
            IAccessible a;object c;if(!Legacy(e,out a,out c))throw new InvalidOperationException("OBS accessibility action unavailable.");
            if(IsText(k))a.set_accValue(c,(string)val);
            else if(IsCheck(k)||(IsRadio(k)&&(bool)val))a.accDoDefaultAction(c);
        }
        Thread.Sleep(120);
        if(!EqualValue(ReadField(Field(dialog,k),k),val))throw new InvalidOperationException("OBS did not confirm the change.");
    }
    static Dictionary<string,object> Snapshot(AutomationElement d){
        var r=new Dictionary<string,object>();r["open"]=d!=null;
        if(d==null)return r;
        var values=new Dictionary<string,object>();var editable=new Dictionary<string,object>();
        foreach(string k in Fields.Keys)try{var e=Field(d,k);values[k]=ReadField(e,k);editable[k]=Editable(e,k)&&values[k]!=null;}catch{values[k]=null;editable[k]=false;}
        r["fields"]=values;r["editable"]=editable;
        return r;
    }
    static int Emit(object result){Console.WriteLine(Json.Serialize(result));return 0;}
    static int FormCommand(string command){
        var d=NativeDialog();
        if(command=="--form"||d==null)return Emit(Snapshot(d));
        var input=Json.Deserialize<Dictionary<string,object>>(Console.In.ReadToEnd());
        var errors=new Dictionary<string,string>();
        if(command=="--apply"){
            foreach(var kv in input){
                string k=kv.Key;object val=kv.Value;
                if(!Fields.ContainsKey(k)||k=="thumbnail"||((IsText(k)||IsCombo(k))&&!(val is string))||((IsCheck(k)||IsRadio(k))&&!(val is bool))){errors[k]="Invalid field.";continue;}
                if((IsText(k)||IsCombo(k))&&((string)val).Length>(k=="description"?5000:100)){errors[k]="Value too long.";continue;}
                try{SetField(d,k,val);}catch(Exception ex){errors[k]=ex.Message;}
            }
            var result=Snapshot(NativeDialog());result["errors"]=errors;return Emit(result);
        }
        if(command=="--commit"){
            object action,confirm;
            if(!input.TryGetValue("action",out action)||!input.TryGetValue("confirm",out confirm)||!Object.Equals(action,confirm))return Emit(new {open=true,error="Explicit confirmation required."});
            string name=action as string;string suffix=name=="cancel"?"cancelButton":name=="create"?"saveButton":name=="start"?"okButton":null;
            if(suffix==null)return Emit(new {open=true,error="Unknown action."});
            var b=Exact(d,DialogId+".widget."+suffix);
            if(b==null||!b.Current.IsEnabled||b.Current.IsOffscreen||b.Current.ControlType!=ControlType.Button)return Emit(new {open=true,error="OBS button unavailable."});
            var invoke=Pattern(b,InvokePattern.Pattern) as InvokePattern;
            if(invoke!=null){invoke.Invoke();}
            else{IAccessible a;object child;if(!Legacy(b,out a,out child))return Emit(new {open=true,error="OBS action is unavailable."});a.accDoDefaultAction(child);}
            return Emit(new {requested=true,message="Action sent to native OBS. Check its result before retrying."});
        }
        if(command=="--tab"){
            object t;if(!input.TryGetValue("tab",out t))return Emit(new {error="Missing tab."});
            string name=(string)t=="existing"?"Select Existing Broadcast":(string)t=="new"?"Create New Broadcast":null;
            if(name==null)return Emit(new {error="Invalid tab."});
            var choices=d.FindAll(TreeScope.Descendants,new AndCondition(new PropertyCondition(AutomationElement.AutomationIdProperty,DialogId+".tabWidget.qt_tabwidget_tabbar"),new PropertyCondition(AutomationElement.NameProperty,name)));
            foreach(AutomationElement b in choices){
                var sp=Pattern(b,SelectionItemPattern.Pattern) as SelectionItemPattern;
                if(sp!=null){sp.Select();return Emit(new {requested=true});}
                IAccessible a;object child;if(Legacy(b,out a,out child)){a.accDoDefaultAction(child);return Emit(new {requested=true});}
            }
            return Emit(new {error="OBS tab action unavailable. Select it on the PC."});
        }
        return Emit(new {error="Invalid command."});
    }

    [MTAThread] static int Main(string[] args){
        Console.InputEncoding=System.Text.Encoding.UTF8;Console.OutputEncoding=new System.Text.UTF8Encoding(false);
        if(args.Length==1&&args[0]=="--self-test"){
            bool ok=IsButton(ButtonId,"Manage Broadcast")&&IsButton("OBSApp.OBSBasic.controlsDock.X.broadcastButton","Translated")&&
                !IsButton("OBSApp.OBSBasic.controlsDock.X.streamButton","Start Streaming")&&
                !IsButton("OBSApp.OBSYoutubeActions.widget.okButton","Create broadcast and start streaming")&&
                !IsButton("Other.button","Manage Broadcast")&&IsDialog(DialogId,"")&&IsDialog("","YouTube Broadcast Setup - Channel: Test");
            return Finish(ok?0:1,ok?"BRIDGE_SELECTOR_SELF_TEST_OK":"BRIDGE_SELECTOR_SELF_TEST_FAILED");
        }
        if(args.Length==1&&(args[0]=="--form"||args[0]=="--apply"||args[0]=="--commit"||args[0]=="--tab")){try{return FormCommand(args[0]);}catch{return Emit(new {error="Native OBS accessibility request failed."});}}
        if(args.Length!=1||args[0]!="--open")return Finish(9,"INVALID_COMMAND");
        try{return Open();}catch{return Finish(7,"OBS_ACCESSIBILITY_UNAVAILABLE");}
    }
}
