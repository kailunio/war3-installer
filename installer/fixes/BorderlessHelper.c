/* Built for x86_64 Windows without a CRT. Runs only inside the game prefix.
   Changes the Windows window style, so Wine owns both the border and client size.
   Bounded startup negotiation only; --restore restores the saved window settings. */
typedef void *HANDLE;typedef HANDLE HWND;typedef HANDLE HMONITOR;
typedef unsigned long DWORD;typedef int BOOL;typedef long LONG;typedef long long LONG_PTR;typedef unsigned long long ULONG_PTR;
typedef struct {LONG left,top,right,bottom;} RECT;
typedef struct {DWORD cbSize;RECT rcMonitor,rcWork;DWORD dwFlags;} MONITORINFO;
#define API __declspec(dllimport)
API HWND CreateWindowExA(DWORD,const char*,const char*,DWORD,int,int,int,int,HWND,HANDLE,HANDLE,void*);API BOOL DestroyWindow(HWND);API BOOL SetProcessDpiAwarenessContext(HANDLE);
API HWND FindWindowA(const char*,const char*);API BOOL IsWindow(HWND);
API LONG_PTR GetWindowLongPtrA(HWND,int);API LONG_PTR SetWindowLongPtrA(HWND,int,LONG_PTR);
API BOOL GetWindowRect(HWND,RECT*);API BOOL GetClientRect(HWND,RECT*);
API HMONITOR MonitorFromWindow(HWND,DWORD);API BOOL GetMonitorInfoA(HMONITOR,MONITORINFO*);
API BOOL SetWindowPos(HWND,HWND,int,int,int,int,unsigned);
API BOOL SetPropA(HWND,const char*,HANDLE);API HANDLE GetPropA(HWND,const char*);API HANDLE RemovePropA(HWND,const char*);
API void Sleep(DWORD);API void ExitProcess(unsigned);API char *GetCommandLineA(void);
API HANDLE GetStdHandle(DWORD);API BOOL WriteFile(HANDLE,const void*,DWORD,DWORD*,void*);
static const char *keys[]={"WC3BL.style","WC3BL.exstyle","WC3BL.x","WC3BL.y","WC3BL.w","WC3BL.h"};
static void out(const char *s){DWORD n=0,len=0;while(s[len])len++;WriteFile(GetStdHandle((DWORD)-12),s,len,&n,0);}
static void num(LONG_PTR v){char b[24];int i=23;b[i]=0;unsigned long long a;if(v<0){out("-");a=(unsigned long long)(-v);}else a=(unsigned long long)v;do{b[--i]=(char)('0'+a%10);a/=10;}while(a);out(b+i);}
static void report(HWND w){RECT r,c;GetWindowRect(w,&r);GetClientRect(w,&c);out("[WC3 Win32Borderless] style=");num(GetWindowLongPtrA(w,-16));out(" frame=");num(r.left);out(",");num(r.top);out(" ");num(r.right-r.left);out("x");num(r.bottom-r.top);out(" client=");num(c.right-c.left);out("x");num(c.bottom-c.top);out("\n");}
static int contains(const char *s,const char *t){for(;*s;s++){const char *a=s,*b=t;while(*a&&*a==*b){a++;b++;}if(!*b)return 1;}return 0;}
static int equal(const RECT *a,const RECT *b){return a->left==b->left&&a->top==b->top&&a->right==b->right&&a->bottom==b->bottom;}
void mainCRTStartup(void){
 SetProcessDpiAwarenessContext((HANDLE)(LONG_PTR)-4);
 char *cmd=GetCommandLineA();int selftest=contains(cmd,"--selftest");
 HWND w=selftest?CreateWindowExA(0,"STATIC","WC3 Borderless Selftest",0x00cf0000,100,100,640,400,0,0,0,0):0;for(int i=0;i<100&&!w;i++){w=FindWindowA(0,"Warcraft III");if(!w)Sleep(100);}if(!w){out("[WC3 Win32Borderless] game window not found\n");ExitProcess(2);}
 if(contains(cmd,"--probe")){report(w);ExitProcess(0);}
 if(contains(cmd,"--restore")){
  if(!GetPropA(w,keys[0])){out("[WC3 Win32Borderless] no saved window settings\n");ExitProcess(3);}
  LONG_PTR v[6];for(int i=0;i<6;i++)v[i]=(LONG_PTR)GetPropA(w,keys[i])-1;
  SetWindowLongPtrA(w,-16,v[0]);SetWindowLongPtrA(w,-20,v[1]);
  BOOL ok=SetWindowPos(w,(HWND)(LONG_PTR)-2,(int)v[2],(int)v[3],(int)v[4],(int)v[5],0x20|0x10|0x200);
  if(ok)for(int i=0;i<6;i++)RemovePropA(w,keys[i]);report(w);ExitProcess(ok?0:4);
 }
 Sleep(1500);if(!IsWindow(w))ExitProcess(2);
 RECT original;GetWindowRect(w,&original);
 if(!GetPropA(w,keys[0])){
  LONG_PTR v[6];v[0]=GetWindowLongPtrA(w,-16);v[1]=GetWindowLongPtrA(w,-20);v[2]=original.left;v[3]=original.top;v[4]=original.right-original.left;v[5]=original.bottom-original.top;
  for(int i=0;i<6;i++)if(!SetPropA(w,keys[i],(HANDLE)(v[i]+1))){out("[WC3 Win32Borderless] cannot save window settings\n");ExitProcess(5);}
 }
 unsigned changed=0,stable=0;
 for(int i=0;i<25;i++){
  if(!IsWindow(w))ExitProcess(2);
  MONITORINFO mi;mi.cbSize=sizeof(mi);if(!GetMonitorInfoA(MonitorFromWindow(w,2),&mi))ExitProcess(6);
  RECT r;GetWindowRect(w,&r);LONG_PTR style=GetWindowLongPtrA(w,-16),exstyle=GetWindowLongPtrA(w,-20);
  const LONG_PTR decorations=0x00c00000|0x00040000|0x00080000|0x00020000|0x00010000;
  LONG_PTR desired=(style&~decorations)|0x80000000LL;
  if(style!=desired||!equal(&r,&mi.rcMonitor)){
   stable=0;changed++;SetWindowLongPtrA(w,-16,desired);SetWindowLongPtrA(w,-20,exstyle&~(LONG_PTR)(0x1|0x100|0x200|0x8));
   if(!SetWindowPos(w,(HWND)(LONG_PTR)-2,mi.rcMonitor.left,mi.rcMonitor.top,mi.rcMonitor.right-mi.rcMonitor.left,mi.rcMonitor.bottom-mi.rcMonitor.top,0x20|0x10|0x200)){out("[WC3 Win32Borderless] SetWindowPos failed\n");ExitProcess(7);}
   report(w);
  }else if(++stable>=5){out("[WC3 Win32Borderless] stable; changes=");num(changed);out("\n");report(w);
   if(selftest){
    LONG_PTR v[6];for(int k=0;k<6;k++)v[k]=(LONG_PTR)GetPropA(w,keys[k])-1;
    SetWindowLongPtrA(w,-16,v[0]);SetWindowLongPtrA(w,-20,v[1]);SetWindowPos(w,(HWND)(LONG_PTR)-2,(int)v[2],(int)v[3],(int)v[4],(int)v[5],0x20|0x10|0x200);
    RECT restored;GetWindowRect(w,&restored);int ok=GetWindowLongPtrA(w,-16)==v[0]&&restored.left==v[2]&&restored.top==v[3]&&restored.right-restored.left==v[4]&&restored.bottom-restored.top==v[5];
    out(ok?"[WC3 Win32Borderless] selftest apply+restore PASS\n":"[WC3 Win32Borderless] selftest restore FAILED\n");DestroyWindow(w);ExitProcess(ok?0:9);
   }ExitProcess(0);}
  Sleep(200);
 }
 out("[WC3 Win32Borderless] startup layout did not settle\n");report(w);ExitProcess(8);
}
