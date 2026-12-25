package in.oneyem.oncue;
import android.animation.ValueAnimator;
import android.app.*;
import android.os.*;
import android.view.*;
import android.view.animation.*;
import android.widget.*;
import android.webkit.*;
import android.webkit.CookieManager;
import android.hardware.Camera;
import android.content.*;
import android.content.res.ColorStateList;
import android.net.Uri;
import android.graphics.*;
import android.graphics.drawable.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Enumeration;
import java.util.LinkedHashMap;
import org.json.*;
import android.graphics.drawable.Drawable;
import com.google.zxing.*;
import com.google.zxing.common.HybridBinarizer;
import com.google.zxing.qrcode.QRCodeReader;

public class Main extends Activity {
 final int BG=0xff0f1216, CARD=0xff171c21, INK=0xfff2f6f4, DIM=0xffa0acb3, LIME=0xffc8f66a;
 FrameLayout root; LinearLayout body; Camera cam; SurfaceHolder cameraHolder; WebView web; volatile Uri origin; ValueCallback<Uri[]> upload; 
 boolean scanning, splash=true, connectionError, discovering; int generation=0;
 int dp(float n){return Math.round(n*getResources().getDisplayMetrics().density);}
 boolean motion(){return ValueAnimator.areAnimatorsEnabled();}
 GradientDrawable bg(int color,int radius){GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(radius));return d;}
 GradientDrawable gradient(int first,int last,int radius){GradientDrawable d=new GradientDrawable(GradientDrawable.Orientation.TL_BR,new int[]{first,last});d.setCornerRadius(dp(radius));return d;}
 LinearLayout vertical(){LinearLayout l=new LinearLayout(this);l.setOrientation(1);return l;}
 TextView text(String s,int size,int color,boolean bold){TextView t=new TextView(this);t.setText(s);t.setTextSize(size);t.setTextColor(color);t.setFontFeatureSettings("kern");t.setTypeface(Typeface.create("sans-serif",bold?Typeface.BOLD:Typeface.NORMAL));t.setLineSpacing(dp(3),1);return t;}
 void add(LinearLayout box,View v,int height,int top){LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,height<0?height:dp(height));p.topMargin=dp(top);box.addView(v,p);}
 TextView action(LinearLayout box,String s,boolean primary,View.OnClickListener f){TextView t=text(s,16,primary?BG:INK,true);t.setGravity(Gravity.CENTER);t.setPadding(dp(12),0,dp(12),0);t.setBackground(new RippleDrawable(ColorStateList.valueOf(0x22000000),bg(primary?LIME:0xff242c32,12),null));t.setOnClickListener(f);t.setFocusable(true);t.setClickable(true);add(box,t,48,9);return t;}
 ImageView logo(int resource){ImageView i=new ImageView(this);i.setImageResource(resource);i.setScaleType(ImageView.ScaleType.FIT_CENTER);return i;}
 void animate(View v){if(motion()){v.setAlpha(0);v.setTranslationY(dp(12));v.animate().alpha(1).translationY(0).setDuration(260).setInterpolator(new DecelerateInterpolator()).start();}}
 @Override public void onCreate(Bundle b){super.onCreate(b);getWindow().setStatusBarColor(BG);getWindow().setNavigationBarColor(BG);getWindow().clearFlags(WindowManager.LayoutParams.FLAG_SECURE);root=new FrameLayout(this);root.setBackgroundColor(BG);setContentView(root);intro();}
 void clear(){generation++;scanning=false;discovering=false;connectionError=false;stop();if(upload!=null){upload.onReceiveValue(null);upload=null;}if(web!=null){root.removeAllViews();web.destroy();web=null;}root.removeAllViews();body=vertical();root.addView(body,new FrameLayout.LayoutParams(-1,-1));}
 void intro(){
   clear();final int gen=generation;body.setGravity(Gravity.CENTER);body.setBackgroundColor(BG);
   ImageView mark=logo(R.drawable.oncue_icon);body.addView(mark,dp(96),dp(96));
   ImageView word=logo(R.drawable.oncue_logo);LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(dp(176),dp(54));lp.topMargin=dp(16);body.addView(word,lp);
   if(motion()){mark.setScaleX(.88f);mark.setScaleY(.88f);mark.setAlpha(.25f);mark.animate().alpha(1).scaleX(1).scaleY(1).setDuration(380).setInterpolator(new DecelerateInterpolator()).start();word.setAlpha(0);word.setTranslationY(dp(5));word.animate().alpha(1).translationY(0).setStartDelay(90).setDuration(300).start();}
   TextView status=text("Starting OnCue",13,DIM,false);status.setGravity(Gravity.CENTER);add(body,status,-2,20);
   ProgressBar rail=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);rail.setIndeterminate(true);rail.setIndeterminateTintList(ColorStateList.valueOf(LIME));LinearLayout.LayoutParams rp=new LinearLayout.LayoutParams(dp(108),dp(3));rp.topMargin=dp(12);body.addView(rail,rp);
   root.postDelayed(()->{if(!isFinishing()&&splash&&gen==generation){splash=false;home();}},motion()?520:70);
 }
 LinearLayout horizontal(){LinearLayout x=new LinearLayout(this);x.setOrientation(0);x.setGravity(Gravity.CENTER_VERTICAL);return x;}
 EditText field(LinearLayout box,String hint,String val,int type){EditText e=new EditText(this);e.setTextColor(INK);e.setHintTextColor(DIM);e.setTextSize(15);e.setSingleLine(true);e.setInputType(type);e.setHint(hint);e.setText(val);e.setPadding(dp(13),dp(8),dp(13),dp(8));e.setBackground(bg(0xff0e1216,10));add(box,e,52,8);return e;}
 LinearLayout card(LinearLayout box){LinearLayout c=vertical();c.setPadding(dp(16),dp(13),dp(16),dp(15));c.setBackground(bg(CARD,14));add(box,c,-2,12);return c;}
 JSONArray profiles(){try{return new JSONArray(getPreferences(0).getString("profiles","[]"));}catch(Exception e){return new JSONArray();}}
 void saveProfile(String url,String name){JSONArray old=profiles(),next=new JSONArray();boolean hit=false;for(int i=0;i<old.length();i++){JSONObject o=old.optJSONObject(i);if(o==null)continue;if(url.equals(o.optString("url"))){if(name==null)name=o.optString("name");hit=true;continue;}next.put(o);}try{JSONObject o=new JSONObject();o.put("url",url);o.put("name",name==null||name.trim().isEmpty()?"PC "+Uri.parse(url).getHost():name.trim().substring(0,Math.min(60,name.trim().length())));next.put(o);}catch(Exception e){}getPreferences(0).edit().putString("profiles",next.toString()).apply();}
 void removeProfile(String url){JSONArray old=profiles(),next=new JSONArray();for(int i=0;i<old.length();i++){JSONObject o=old.optJSONObject(i);if(o!=null&&!url.equals(o.optString("url")))next.put(o);}android.content.SharedPreferences.Editor edit=getPreferences(0).edit().putString("profiles",next.toString());if(url.equals(getPreferences(0).getString("base","")))edit.remove("base");edit.apply();home();}
 void renameProfile(String url,String name){EditText e=new EditText(this);e.setSingleLine(true);e.setText(name);new AlertDialog.Builder(this).setTitle("Connection name").setView(e).setPositiveButton("Save",(d,w)->{saveProfile(url,e.getText().toString());home();}).setNegativeButton("Cancel",null).show();}
 void home(){
   splash=false;clear();body.setBackgroundColor(BG);ScrollView scroll=new ScrollView(this);scroll.setFillViewport(true);scroll.setClipToPadding(false);body.addView(scroll,new LinearLayout.LayoutParams(-1,-1));LinearLayout box=vertical();box.setPadding(dp(18),dp(16),dp(18),dp(24));scroll.addView(box);
   LinearLayout logoRow=horizontal();ImageView icon=logo(R.drawable.oncue_icon);logoRow.addView(icon,dp(34),dp(34));TextView word=text("OnCue",23,INK,true);word.setPadding(dp(8),0,0,0);logoRow.addView(word,new LinearLayout.LayoutParams(0,-2,1));add(box,logoRow,-2,0);
   add(box,text("Connect to your PC",28,INK,true),-2,18);add(box,text("Choose a saved connection or pair a new device.",14,DIM,false),-2,6);
   String saved=getPreferences(0).getString("base","");if(!saved.isEmpty()&&allowed(saved,false)&&profiles().length()==0)saveProfile(saved,null);
   JSONArray savedList=profiles();
   if(!saved.isEmpty()&&allowed(saved,false))action(box,"Reconnect to last PC",true,v->open(saved));
   if(savedList.length()>0){
      add(box,text("Saved connections",18,INK,true),-2,22);
      for(int i=0;i<savedList.length();i++){JSONObject o=savedList.optJSONObject(i);if(o==null)continue;String u=o.optString("url"),n=o.optString("name");if(!allowed(u,false))continue;LinearLayout c=card(box);add(c,text(n,16,INK,true),-2,0);add(c,text(u,12,DIM,false),-2,3);TextView status=text("Checking connection...",13,DIM,false);add(c,status,-2,6);action(c,"Connect",false,v->open(u));LinearLayout opts=horizontal();TextView rename=text("Rename",13,LIME,true);rename.setPadding(dp(4),dp(9),dp(14),dp(3));rename.setOnClickListener(v->renameProfile(u,n));opts.addView(rename);TextView remove=text("Remove",13,DIM,true);remove.setPadding(dp(8),dp(9),dp(6),dp(3));remove.setOnClickListener(v->new AlertDialog.Builder(this).setTitle("Remove connection?").setNegativeButton("Cancel",null).setPositiveButton("Remove",(d,w)->removeProfile(u)).show());opts.addView(remove);add(c,opts,-2,0);probe(u,status,generation);}
   }
   add(box,text("Pair a new PC",18,INK,true),-2,22);
   LinearLayout scanCard=card(box);add(scanCard,text("Scan QR",17,INK,true),-2,0);add(scanCard,text("Local Wi-Fi or Anywhere connection.",13,DIM,false),-2,4);action(scanCard,"Scan pairing QR",savedList.length()==0,v->scan());
   LinearLayout discover=card(box);add(discover,text("Auto discover",17,INK,true),-2,0);TextView discoverStatus=text("Find a PC on the same Wi-Fi or LAN.",13,DIM,false);add(discover,discoverStatus,-2,5);LinearLayout found=vertical();add(discover,found,-2,0);
   TextView search=action(discover,"Search nearby PCs",false,v->discover(found,discoverStatus));
   LinearLayout manualCard=card(box);TextView manualTitle=text("Manual connection  +",16,INK,true);manualTitle.setPadding(0,dp(5),0,dp(5));manualTitle.setFocusable(true);add(manualCard,manualTitle,-2,0);LinearLayout manual=vertical();add(manualCard,manual,-2,0);manual.setVisibility(View.GONE);manualTitle.setOnClickListener(v->{boolean show=manual.getVisibility()!=View.VISIBLE;manual.setVisibility(show?View.VISIBLE:View.GONE);manualTitle.setText(show?"Manual connection  -":"Manual connection  +");});
   add(manual,text("Enter the address shown in OnCue on your PC.",13,DIM,false),-2,5);
   EditText name=field(manual,"Connection name","",1),ip=field(manual,"PC IP address","",1),port=field(manual,"OnCue port","8787",2);
   action(manual,"Connect manually",true,v->{String u="http://"+ip.getText().toString().trim()+":"+port.getText().toString().trim();if(!allowed(u,false)){Toast.makeText(this,"Enter a private IPv4 address and a valid port.",Toast.LENGTH_LONG).show();return;}saveProfile(u,name.getText().toString());open(u);});
   if(savedList.length()==0)discover(found,discoverStatus);
 }
 void probe(String url,TextView label,int gen){new Thread(()->{String status="Offline";boolean online=false;HttpURLConnection c=null;try{c=(HttpURLConnection)new URL(url+(url.endsWith("/")?"":"/")+(url.startsWith("http:")?"discover":"")).openConnection();c.setRequestMethod("GET");c.setConnectTimeout(1600);c.setReadTimeout(1600);c.setInstanceFollowRedirects(false);if(c.getResponseCode()==200){online=true;status="Online Â· OnCue reachable";if(url.startsWith("http:")){java.util.Scanner scanner=new java.util.Scanner(c.getInputStream(),"UTF-8").useDelimiter("\\A");String raw=scanner.hasNext()?scanner.next():"";scanner.close();JSONObject obj=new JSONObject(raw);if(!"OnCue".equals(obj.optString("app"))){online=false;status="Not an OnCue PC";}else status=obj.optBoolean("obsOnline")?"Online Â· OBS connected":"Online Â· OBS offline";}}}catch(Exception e){}finally{if(c!=null)c.disconnect();}final String msg=status;final boolean ok=online;runOnUiThread(()->{if(gen==generation){label.setText(msg);label.setTextColor(ok?LIME:DIM);}});}).start();}
 void discover(LinearLayout found,TextView status){if(discovering)return;discovering=true;int gen=generation;found.removeAllViews();status.setText("Searching local networkâ€¦");new Thread(()->{LinkedHashMap<String,Boolean> results=new LinkedHashMap<>();try(DatagramSocket socket=new DatagramSocket()){socket.setBroadcast(true);socket.setSoTimeout(350);byte[] data="ONCUE_DISCOVER_V1".getBytes(StandardCharsets.UTF_8);ArrayList<InetAddress> targets=new ArrayList<>();targets.add(InetAddress.getByName("255.255.255.255"));Enumeration<NetworkInterface> all=NetworkInterface.getNetworkInterfaces();while(all!=null&&all.hasMoreElements()){NetworkInterface ni=all.nextElement();for(InterfaceAddress addr:ni.getInterfaceAddresses())if(addr.getBroadcast()!=null)targets.add(addr.getBroadcast());}for(InetAddress target:targets)try{socket.send(new DatagramPacket(data,data.length,target,8788));}catch(Exception ignored){}
 long deadline=SystemClock.uptimeMillis()+1800;while(SystemClock.uptimeMillis()<deadline){try{byte[] bytes=new byte[256];DatagramPacket pkt=new DatagramPacket(bytes,bytes.length);socket.receive(pkt);JSONObject obj=new JSONObject(new String(pkt.getData(),0,pkt.getLength(),StandardCharsets.UTF_8));String u="http://"+pkt.getAddress().getHostAddress()+":"+obj.optInt("port");if("OnCue".equals(obj.optString("app"))&&allowed(u,false)&&results.size()<16)results.put(u,obj.optBoolean("obsOnline"));}catch(SocketTimeoutException ignored){}catch(Exception ignored){}}}catch(Exception ignored){}
 runOnUiThread(()->{if(gen!=generation)return;discovering=false;found.removeAllViews();status.setText(results.isEmpty()?"No PCs found. Use QR or manual connection; check Wi-Fi and Windows Firewall.":results.size()+" OnCue PC(s) found");for(java.util.Map.Entry<String,Boolean> e:results.entrySet()){String u=e.getKey();add(found,text(u+(e.getValue()?" Â· OBS online":" Â· OBS offline"),13,e.getValue()?LIME:DIM,false),-2,12);action(found,"Connect to this PC",false,v->open(u));}});}).start();}
 void scan(){if(checkSelfPermission("android.permission.CAMERA")!=0){requestPermissions(new String[]{"android.permission.CAMERA"},1);return;}clear();scanning=true;body.setPadding(dp(20),dp(18),dp(20),dp(20));add(body,text("Scan pairing code",26,INK,true),-2,0);add(body,text("Align the QR code inside the frame.",14,DIM,false),-2,8);
 FrameLayout frame=new FrameLayout(this);frame.setBackground(bg(CARD,22));LinearLayout.LayoutParams fp=new LinearLayout.LayoutParams(-1,0,1);fp.topMargin=dp(18);body.addView(frame,fp);
 SurfaceView prev=new SurfaceView(this);frame.addView(prev,new FrameLayout.LayoutParams(-1,-1));frame.addView(new ScanFrame(this),new FrameLayout.LayoutParams(-1,-1));action(body,"Cancel",false,v->home());
 prev.getHolder().addCallback(new SurfaceHolder.Callback(){public void surfaceChanged(SurfaceHolder h,int f,int w,int x){}public void surfaceDestroyed(SurfaceHolder h){if(cameraHolder==h)stop();}public void surfaceCreated(SurfaceHolder h){if(!scanning)return;try{cameraHolder=h;cam=Camera.open();Camera.Parameters p=cam.getParameters();if(p.getSupportedFocusModes()!=null&&p.getSupportedFocusModes().contains("continuous-picture"))p.setFocusMode("continuous-picture");cam.setParameters(p);cam.setDisplayOrientation(90);cam.setPreviewDisplay(h);cam.startPreview();cam.setOneShotPreviewCallback(Main.this::decode);}catch(Exception e){stop();Toast.makeText(Main.this,"Camera unavailable. Close other camera apps and retry.",Toast.LENGTH_LONG).show();}}});
 }
 class ScanFrame extends View {Paint p=new Paint(3);ScanFrame(Context c){super(c);}protected void onDraw(Canvas c){float w=getWidth(),h=getHeight(),s=Math.min(w,h)*.72f,x=(w-s)/2,y=(h-s)/2,d=dp(24);p.setColor(0x99000000);p.setStyle(Paint.Style.FILL);c.drawRect(0,0,w,y,p);c.drawRect(0,y,x,y+s,p);c.drawRect(x+s,y,w,y+s,p);c.drawRect(0,y+s,w,h,p);p.setColor(LIME);p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(dp(4));p.setStrokeCap(Paint.Cap.ROUND);for(int i=0;i<4;i++){float a=(i%2==0?x:x+s),b=(i<2?y:y+s),dx=i%2==0?d:-d,dy=i<2?d:-d;Path q=new Path();q.moveTo(a+dx,b);q.lineTo(a,b);q.lineTo(a,b+dy);c.drawPath(q,p);}}}
 @Override public void onRequestPermissionsResult(int r,String[] p,int[] a){super.onRequestPermissionsResult(r,p,a);if(r==1&&a.length>0&&a[0]==0)scan();else Toast.makeText(this,"Allow camera access to scan a PC code.",Toast.LENGTH_LONG).show();}
 boolean allowed(String u,boolean pair){try{Uri v=Uri.parse(u);String host=v.getHost();if(host==null||v.getUserInfo()!=null||v.getQuery()!=null)return false;String path=v.getPath();if(path!=null&&!path.isEmpty()&&!"/".equals(path))return false;String f=v.getFragment();if(pair&&(f==null||!f.matches("pair=[A-Za-z0-9_-]{32}")))return false;if(!pair&&f!=null)return false;if("https".equals(v.getScheme()))return host.matches("[a-z0-9-]+[.]trycloudflare[.]com")&&(v.getPort()==-1||v.getPort()==443);if(!"http".equals(v.getScheme())||v.getPort()<1||v.getPort()>65535)return false;String[] a=host.split("[.]");if(a.length!=4)return false;int[] ip=new int[4];for(int i=0;i<4;i++){if(!a[i].matches("[0-9]{1,3}"))return false;ip[i]=Integer.parseInt(a[i]);if(ip[i]>255)return false;}return ip[0]==10||(ip[0]==192&&ip[1]==168)||(ip[0]==172&&ip[1]>=16&&ip[1]<=31);}catch(Exception e){return false;}}
 void decode(byte[] data,Camera c){if(c!=cam||!scanning)return;try{Camera.Size s=c.getParameters().getPreviewSize();String u=new QRCodeReader().decode(new BinaryBitmap(new HybridBinarizer(new PlanarYUVLuminanceSource(data,s.width,s.height,0,0,s.width,s.height,false)))).getText();if(allowed(u,true)){open(u);return;}}catch(Exception ignored){}root.postDelayed(()->{if(cam==c&&scanning)try{c.setOneShotPreviewCallback(this::decode);}catch(RuntimeException ignored){}},150);}
 void stop(){Camera old=cam;cam=null;cameraHolder=null;if(old!=null){try{old.setPreviewCallback(null);old.stopPreview();}catch(Exception ignored){}finally{old.release();}}}
 @Override protected void onPause(){if(scanning)home();android.webkit.CookieManager.getInstance().flush();super.onPause();}
 @Override public void onBackPressed(){if(splash||web!=null||scanning||connectionError)home();else super.onBackPressed();}
 int effectivePort(Uri v){return v.getPort()!=-1?v.getPort():"https".equals(v.getScheme())?443:80;}
 boolean sameOrigin(Uri v){return origin!=null&&v.getScheme()!=null&&v.getScheme().equals(origin.getScheme())&&v.getHost()!=null&&v.getHost().equalsIgnoreCase(origin.getHost())&&effectivePort(v)==effectivePort(origin)&&v.getUserInfo()==null;}
 void open(String url){if(!allowed(url,url.contains("#")))return;if(url.contains("#")){pairQR(url);return;}clear();origin=Uri.parse(url.split("#",2)[0].replaceFirst("/$",""));saveProfile(origin.toString(),null);getPreferences(0).edit().putString("base",origin.toString()).apply();
 ProgressBar progress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);progress.setProgressTintList(ColorStateList.valueOf(LIME));body.addView(progress,new LinearLayout.LayoutParams(-1,dp(3)));
 FrameLayout stage=new FrameLayout(this);body.addView(stage,new LinearLayout.LayoutParams(-1,0,1));web=new WebView(this);CookieManager.getInstance().setAcceptCookie(true);web.setBackgroundColor(BG);stage.addView(web,new FrameLayout.LayoutParams(-1,-1));LinearLayout loading=vertical();loading.setGravity(Gravity.CENTER);loading.setBackgroundColor(BG);stage.addView(loading,new FrameLayout.LayoutParams(-1,-1));loading.addView(logo(R.drawable.oncue_icon),dp(76),dp(76));TextView loadingTitle=text("Connecting to your PC",20,INK,true);loadingTitle.setGravity(Gravity.CENTER);add(loading,loadingTitle,-2,20);TextView loadingHint=text("Preparing your stream controls",14,DIM,false);loadingHint.setGravity(Gravity.CENTER);add(loading,loadingHint,-2,8);ProgressBar spinner=new ProgressBar(this);spinner.setIndeterminateTintList(ColorStateList.valueOf(LIME));LinearLayout.LayoutParams sp=new LinearLayout.LayoutParams(dp(28),dp(28));sp.topMargin=dp(24);loading.addView(spinner,sp);WebSettings s=web.getSettings();s.setJavaScriptEnabled(true);s.setDomStorageEnabled(true);s.setCacheMode(WebSettings.LOAD_NO_CACHE);s.setUseWideViewPort(true);s.setLoadWithOverviewMode(false);s.setSupportZoom(false);s.setBuiltInZoomControls(false);s.setDisplayZoomControls(false);web.setHorizontalScrollBarEnabled(false);web.setOverScrollMode(View.OVER_SCROLL_NEVER);s.setAllowFileAccess(false);s.setAllowContentAccess(false);s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
 web.setWebViewClient(new WebViewClient(){@Override public WebResourceResponse shouldInterceptRequest(WebView w,WebResourceRequest request){return mobileAsset(request);}@Override public boolean shouldOverrideUrlLoading(WebView w,WebResourceRequest r){Uri u=r.getUrl();if(r.isForMainFrame()&&r.hasGesture()&&"oncue".equals(u.getScheme())&&"connections".equals(u.getHost())){root.post(()->home());return true;}if(sameOrigin(u))return false;if(r.isForMainFrame()&&r.hasGesture()&&"https".equals(u.getScheme())&&"studio.youtube.com".equals(u.getHost()))try{startActivity(new Intent(Intent.ACTION_VIEW,u));}catch(ActivityNotFoundException ignored){}return true;}@Override public void onReceivedError(WebView w,WebResourceRequest r,WebResourceError e){if(r.isForMainFrame()&&w==web){clear();connectionError=true;body.setPadding(dp(24),dp(40),dp(24),dp(24));add(body,text("Connection lost",28,INK,true),-2,0);add(body,text("Check that OnCue is running on your PC and both devices can reach it.",16,DIM,false),-2,12);action(body,"Try again",true,v->open(url));action(body,"Back to connections",false,v->home());}}});
 web.setWebChromeClient(new WebChromeClient(){@Override public void onProgressChanged(WebView w,int n){progress.setProgress(n);progress.setVisibility(n==100?View.GONE:View.VISIBLE);if(n==100&&loading.getVisibility()==View.VISIBLE){if(motion())loading.animate().alpha(0).setDuration(120).withEndAction(()->loading.setVisibility(View.GONE)).start();else loading.setVisibility(View.GONE);}}@Override public boolean onShowFileChooser(WebView w,ValueCallback<Uri[]> cb,FileChooserParams p){if(upload!=null)upload.onReceiveValue(null);upload=cb;try{startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("image/*").addCategory(Intent.CATEGORY_OPENABLE),3);return true;}catch(ActivityNotFoundException e){upload.onReceiveValue(null);upload=null;return true;}}});web.loadUrl(origin.toString()+"/");}

 void pairQR(String url){
   if(!allowed(url,true))return;
   Uri parsed=Uri.parse(url);final String base=url.split("#",2)[0].replaceFirst("/$","");final String token=parsed.getFragment().substring(5);
   clear();connectionError=true;final int gen=generation;body.setPadding(dp(24),dp(40),dp(24),dp(24));
   add(body,text("Pairing with your PC",24,INK,true),-2,16);
   add(body,text("Checking the QR code and saving your connection.",15,DIM,false),-2,12);
   ProgressBar spin=new ProgressBar(this);spin.setIndeterminateTintList(ColorStateList.valueOf(LIME));add(body,spin,40,24);
   action(body,"Back to connections",false,v->home());
   new Thread(()->{
      HttpURLConnection conn=null;String cookie=null,error=null;
      try{
       conn=(HttpURLConnection)new URL(base+"/api/pair").openConnection();
       conn.setRequestMethod("POST");conn.setInstanceFollowRedirects(false);conn.setUseCaches(false);
       conn.setConnectTimeout(6500);conn.setReadTimeout(10000);conn.setDoOutput(true);
       conn.setRequestProperty("Origin",base);conn.setRequestProperty("X-OnCue","1");conn.setRequestProperty("Content-Type","application/json");
       byte[] data=new JSONObject().put("code",token).toString().getBytes(StandardCharsets.UTF_8);
       conn.setFixedLengthStreamingMode(data.length);
       try(java.io.OutputStream out=conn.getOutputStream()){out.write(data);}
       int status=conn.getResponseCode();
       if(status==200){
         for(java.util.Map.Entry<String,java.util.List<String>> entry:conn.getHeaderFields().entrySet())
           if(entry.getKey()!=null&&entry.getKey().equalsIgnoreCase("Set-Cookie"))
             for(String value:entry.getValue())if(value.matches("(?i)^oncue=[A-Za-z0-9_-]{43};[^\\r\\n]*$"))cookie=value;
         if(cookie==null)error="PC did not send a valid pairing session. Generate a fresh QR.";
       }else{
         String msg="QR pairing was rejected. Generate a fresh QR in OnCue on your PC.";
         java.io.InputStream in=conn.getErrorStream();
         if(in!=null)try(java.io.InputStream stream=in){byte[] b=new byte[4096];int n=stream.read(b);if(n>0){String detail=new JSONObject(new String(b,0,n,StandardCharsets.UTF_8)).optString("error","");if(!detail.isEmpty()&&detail.length()<250)msg=detail;}}catch(Exception ignored){}
         error=msg;
       }
      }catch(Exception ex){error="Could not reach OnCue or confirm pairing. Check the network and scan a fresh QR.";}
      finally{if(conn!=null)conn.disconnect();}
      final String session=cookie,reason=error;
      runOnUiThread(()->{
        if(gen!=generation||isFinishing())return;
        if(reason!=null||session==null){pairError(reason);return;}
        CookieManager cm=CookieManager.getInstance();cm.setAcceptCookie(true);
        cm.setCookie(base+"/",session,ok->{
          if(gen!=generation||isFinishing())return;
          if(!Boolean.TRUE.equals(ok)){pairError("The pairing session could not be saved. Scan a new QR.");return;}
          cm.flush();open(base);
        });
      });
   }).start();
 }
 void pairError(String reason){
   clear();connectionError=true;body.setPadding(dp(24),dp(40),dp(24),dp(24));
   add(body,text("Pairing not completed",24,INK,true),-2,16);
   add(body,text(reason==null?"Try a fresh QR from OnCue.":reason,15,DIM,false),-2,12);
   action(body,"Scan a new QR",true,v->scan());action(body,"Back to connections",false,v->home());
 }

 WebResourceResponse mobileAsset(WebResourceRequest request){
   Uri uri=request.getUrl();
   if(!"GET".equals(request.getMethod())||!sameOrigin(uri))return null;
   String path=uri.getPath(), file=null, mime=null;
   if(path==null||path.isEmpty())path="/";
   switch(path){
     case "/": if(!request.isForMainFrame())return null;file="index.html";mime="text/html";break;
     case "/style.css":file="style.css";mime="text/css";break;
     case "/app.js":file="app.js";mime="text/javascript";break;
     case "/symbol.png":file="symbol.png";mime="image/png";break;
     case "/brand.png":file="brand.png";mime="image/png";break;
     case "/icon.svg":file="icon.svg";mime="image/svg+xml";break;
     default:return null;
   }
   try{
     java.util.Map<String,String> headers=new java.util.HashMap<>();
     headers.put("Cache-Control","no-store");headers.put("X-Content-Type-Options","nosniff");
     return new WebResourceResponse(mime,mime.startsWith("image/")?null:"UTF-8",200,"OK",headers,getAssets().open("mobile/"+file));
   }catch(java.io.IOException e){return null;}
 }

 @Override protected void onActivityResult(int r,int c,Intent i){super.onActivityResult(r,c,i);if(r==3&&upload!=null){upload.onReceiveValue(c==RESULT_OK&&i!=null&&i.getData()!=null&&"content".equals(i.getData().getScheme())?new Uri[]{i.getData()}:null);upload=null;}}
 @Override protected void onDestroy(){stop();if(upload!=null)upload.onReceiveValue(null);if(web!=null)web.destroy();super.onDestroy();}
}

