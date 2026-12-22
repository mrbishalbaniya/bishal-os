// Bishal OS Tiny GUI - framebuffer desktop, no X/Wayland. fbdev + PS/2 mouse + tty keys.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <time.h>
#include <termios.h>
#include <sys/mman.h>
#include <sys/mount.h>
#include <sys/ioctl.h>
#include <sys/select.h>
#include <linux/fb.h>
#include "font.h"
static int W,H,stride,bpp; static unsigned char *fb; static unsigned int *back;
static int mx,my,mb,pmb,win=1,wx,wy,drag,dx,dy; // win:0 none 1 about 2 term 3 files 4 clock
static char termline[64]; static int termlen; static char termout[4][64]={"Bishal Tiny Terminal","type help, about, clear","bishal@tiny:~$ ",""};
#define C(r,g,b) (((r)<<16)|((g)<<8)|(b))
static void px(int x,int y,unsigned c){ if(x>=0&&y>=0&&x<W&&y<H) back[y*W+x]=c; }
static void rect(int x,int y,int w,int h,unsigned c){ for(int j=0;j<h;j++)for(int i=0;i<w;i++)px(x+i,y+j,c); }
static void rrect(int x,int y,int w,int h,int r,unsigned c){ for(int j=0;j<h;j++)for(int i=0;i<w;i++){int cx=i<r?r:(i>=w-r?w-r-1:i),cy=j<r?r:(j>=h-r?h-r-1:j); if((i-cx)*(i-cx)+(j-cy)*(j-cy)<=r*r||(i>=r&&i<w-r)||(j>=r&&j<h-r))px(x+i,y+j,c);} }
static void text(int x,int y,const char*s,unsigned c,int sc){ for(;*s;s++,x+=8*sc){ unsigned char ch=*s; for(int j=0;j<16;j++){unsigned char bits=font8x16[ch*16+j]; for(int i=0;i<8;i++) if(bits&(0x80>>i)) rect(x+i*sc,y+j*sc,sc,sc,c);} } }
static int tw(const char*s,int sc){ return strlen(s)*8*sc; }
static void tri(int x0,int y0,int x1,int y1,int x2,int y2,unsigned c){ int mn=y0<y1?(y0<y2?y0:y2):(y1<y2?y1:y2),mx2=y0>y1?(y0>y2?y0:y2):(y1>y2?y1:y2); for(int y=mn;y<=mx2;y++){int xs[3],n=0; int X[3]={x0,x1,x2},Y[3]={y0,y1,y2}; for(int e=0;e<3;e++){int a=e,b=(e+1)%3; if((Y[a]<=y&&Y[b]>y)||(Y[b]<=y&&Y[a]>y)) xs[n++]=X[a]+(y-Y[a])*(X[b]-X[a])/(Y[b]-Y[a]);} if(n>=2){int a=xs[0]<xs[1]?xs[0]:xs[1],b=xs[0]<xs[1]?xs[1]:xs[0]; for(int x=a;x<=b;x++)px(x,y,c);} } }
static void icon(int x,int y,const char*label,unsigned c,int kind){
 rrect(x,y,52,52,10,c);
 if(kind==0){ tri(x+8,y+40,x+26,y+12,x+44,y+40,C(255,255,255)); tri(x+20,y+21,x+26,y+12,x+32,y+21,C(255,170,40)); }
 if(kind==1){ text(x+10,y+18,">_",C(255,255,255),2); }
 if(kind==2){ rect(x+10,y+18,32,24,C(255,200,60)); rect(x+10,y+14,16,8,C(255,200,60)); }
 if(kind==3){ for(int j=0;j<36;j++)for(int i=0;i<36;i++){int d=(i-18)*(i-18)+(j-18)*(j-18); if(d<320&&d>240)px(x+8+i,y+8+j,C(255,255,255));} rect(x+25,y+12,3,14,C(255,255,255)); rect(x+25,y+24,12,3,C(255,255,255)); }
 text(x+26-tw(label,1)/2,y+56,label,C(255,255,255),1);
}
static void draw(void){
 for(int y=0;y<H;y++){int r=10+30*y/H,g=16+40*y/H,b=70+60*(H-y)/H; for(int x=0;x<W;x++)back[y*W+x]=C(r,g,b);}
 // mountains + snow + sun
 for(int j=0;j<46;j++)for(int i=0;i<46;i++){int d=(i-23)*(i-23)+(j-23)*(j-23); if(d<520)px(W-150+i,60+j,C(255,170,40));}
 tri(-80,H-40,W/4,H/3,W/2+60,H-40,C(18,22,64)); tri(W/4-40,H-40,W/2+80,H/4,W-40,H-40,C(12,16,52)); tri(W/2,H-40,W-140,H/3,W+80,H-40,C(8,12,44));
 tri(W/4-28,H/3+52,W/4,H/3,W/4+28,H/3+52,C(240,246,255)); tri(W/2+44,H/4+66,W/2+80,H/4,W/2+116,H/4+66,C(240,246,255));
 text(W/2-tw("Bishal OS",6)/2,54,"Bishal OS",C(255,255,255),6);
 text(W/2-tw("TINY GUI  -  Sagarmatha",2)/2,160,"TINY GUI  -  Sagarmatha",C(170,205,255),2);
 icon(24,36,"About",C(40,90,200),0); icon(24,126,"Terminal",C(30,34,44),1); icon(24,216,"Files",C(190,120,20),2); icon(24,306,"Clock",C(120,60,180),3);
 if(win){
   int ww=460,wh=300; if(wx==0){wx=W/2-230;wy=H/2-120;}
   rrect(wx,wy,ww,wh,12,C(28,32,48)); rrect(wx,wy,ww,38,12,C(40,90,200)); rect(wx,wy+26,ww,12,C(40,90,200));
   const char*titles[]={"","About Bishal OS Tiny","Terminal","Files","Clock"};
   text(wx+16,wy+11,titles[win],C(255,255,255),1);
   rrect(wx+ww-34,wy+7,24,24,6,C(220,60,60)); text(wx+ww-26,wy+11,"X",C(255,255,255),1);
   if(win==1){ icon(wx+28,wy+58,"",C(40,90,200),0); text(wx+100,wy+62,"Bishal OS Tiny GUI",C(255,255,255),2);
     text(wx+100,wy+100,"Kernel 6.6.142-bishal-tiny",C(190,205,235),1); text(wx+100,wy+122,"Framebuffer desktop, no X server",C(190,205,235),1);
     text(wx+100,wy+144,"BusyBox userland - 128 MB RAM",C(190,205,235),1); text(wx+28,wy+190,"Click icons. Drag title bar. Esc quits GUI.",C(255,205,120),1);
     text(wx+28,wy+220,"Smallest Bishal OS with a real GUI.",C(190,205,235),1); }
   if(win==2){ rect(wx+14,wy+50,ww-28,wh-64,C(10,12,18)); for(int i=0;i<3;i++)text(wx+24,wy+62+i*22,termout[i],C(120,255,150),1);
     char buf[80]; snprintf(buf,sizeof buf,"bishal@tiny:~$ %s_",termline); text(wx+24,wy+62+3*22,buf,C(120,255,150),1); }
   if(win==3){ const char*f[]={"/bin/busybox","/bin/tinygui","/etc/banner","/proc  /sys  /dev","/usr/bin/about"}; for(int i=0;i<5;i++){rect(wx+28,wy+62+i*40,26,20,C(255,200,60)); text(wx+68,wy+64+i*40,f[i],C(235,240,255),1);} }
   if(win==4){ time_t t=time(NULL); struct tm*tm=localtime(&t); char buf[32]; strftime(buf,sizeof buf,"%H:%M:%S",tm);
     text(wx+ww/2-tw(buf,5)/2,wy+100,buf,C(255,255,255),5); strftime(buf,sizeof buf,"%Y-%m-%d",tm); text(wx+ww/2-tw(buf,2)/2,wy+200,buf,C(170,205,255),2); }
 }
 // panel
 rect(0,H-44,W,44,C(14,18,34)); rrect(10,H-38,110,32,8,C(40,90,200)); text(28,H-30,"Bishal OS",C(255,255,255),1);
 time_t t=time(NULL); struct tm*tm=localtime(&t); char buf[32]; strftime(buf,sizeof buf,"%H:%M  %Y-%m-%d",tm);
 text(W-tw(buf,1)-16,H-30,buf,C(255,255,255),1);
 // cursor
 for(int j=0;j<20;j++)for(int i=0;i<12;i++) if(i<=j*12/20) px(mx+i,my+j,C(255,255,255));
 for(int j=0;j<20;j++) px(mx,my+j,C(0,0,0));
 // blit
 if(bpp==32){ for(int y=0;y<H;y++) memcpy(fb+y*stride,back+y*W,W*4); }
 else { for(int y=0;y<H;y++)for(int x=0;x<W;x++){unsigned c=back[y*W+x]; unsigned short v=((c>>19)&31)<<11|((c>>10)&63)<<5|((c>>3)&31); memcpy(fb+y*stride+x*2,&v,2);} }
}
static void click(int x,int y){
 if(win&&x>wx+460-34&&x<wx+460-10&&y>wy+7&&y<wy+31){win=0;return;}
 if(win&&y>wy&&y<wy+38&&x>wx&&x<wx+460){drag=1;dx=x-wx;dy=y-wy;return;}
 if(x>24&&x<76){ if(y>36&&y<88)win=1; else if(y>126&&y<178)win=2; else if(y>216&&y<268)win=3; else if(y>306&&y<358)win=4; }
}
int main(void){ mount("dev","/dev","devtmpfs",0,0); mount("proc","/proc","proc",0,0);
 int fd=-1; for(int i=0;i<100&&fd<0;i++){fd=open("/dev/fb0",O_RDWR); if(fd<0)usleep(100000);} if(fd<0){perror("fb0");return 1;}
 struct fb_var_screeninfo v; struct fb_fix_screeninfo f;
 ioctl(fd,FBIOGET_VSCREENINFO,&v); ioctl(fd,FBIOGET_FSCREENINFO,&f);
 W=v.xres;H=v.yres;bpp=v.bits_per_pixel;stride=f.line_length;
 fb=mmap(NULL,stride*H,PROT_READ|PROT_WRITE,MAP_SHARED,fd,0);
 back=malloc(W*H*4); mx=W/2;my=H/2;
 int mouse=-1; for(int i=0;i<50&&mouse<0;i++){mouse=open("/dev/input/mice",O_RDONLY|O_NONBLOCK); if(mouse<0)usleep(100000);}
 struct termios oldt,raw; tcgetattr(0,&oldt); raw=oldt; raw.c_lflag&=~(ICANON|ECHO); raw.c_cc[VMIN]=0;raw.c_cc[VTIME]=0; tcsetattr(0,TCSANOW,&raw);
 printf("\033[?25l"); fflush(stdout);
 while(1){
   fd_set rf; FD_ZERO(&rf); FD_SET(0,&rf); int mfd=0; if(mouse>=0){FD_SET(mouse,&rf);mfd=mouse;}
   struct timeval tv={0,200000}; select(mfd+1,&rf,NULL,NULL,&tv);
   if(mouse>=0&&FD_ISSET(mouse,&rf)){ unsigned char p[3]; while(read(mouse,p,3)==3){ mb=p[0]&1; mx+=(signed char)p[1]; my-=(signed char)p[2];
     if(mx<0)mx=0; if(my<0)my=0; if(mx>=W)mx=W-1; if(my>=H)my=H-1;
     if(drag&&mb){wx=mx-dx;wy=my-dy;} if(!mb)drag=0;
     if(mb&&!pmb)click(mx,my); pmb=mb; } }
   if(FD_ISSET(0,&rf)){ char ch; if(read(0,&ch,1)==1){ if(ch==27)break;
     if(win==2){ if(ch=='\n'||ch=='\r'){ termline[termlen]=0;
        snprintf(termout[0],64,"$ %s",termline);
        if(!strcmp(termline,"help"))snprintf(termout[1],64,"help about clear uname");
        else if(!strcmp(termline,"about"))snprintf(termout[1],64,"Bishal OS Tiny GUI");
        else if(!strcmp(termline,"uname"))snprintf(termout[1],64,"Linux bishal-tiny 6.6.142");
        else if(!strcmp(termline,"clear")){termout[0][0]=0;termout[1][0]=0;}
        else snprintf(termout[1],64,"unknown: %s",termline);
        termlen=0;termline[0]=0; }
       else if((ch==127||ch==8)&&termlen>0)termline[--termlen]=0;
       else if(ch>=32&&ch<127&&termlen<50){termline[termlen++]=ch;termline[termlen]=0;} } } }
   draw();
 }
 tcsetattr(0,TCSANOW,&oldt); printf("\033[?25h\n"); return 0;
}
