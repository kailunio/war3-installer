#define GL_SILENCE_DEPRECATION
#include <OpenGL/gl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <stdatomic.h>
static atomic_uint rectlog,clamps;
static int green(const GLfloat *c){return c[1]>.5f&&c[0]<.35f&&c[2]<.35f;}
static void texparam(GLenum target,GLenum pname,GLint param){
 if(target==GL_TEXTURE_2D&&(pname==GL_TEXTURE_WRAP_S||pname==GL_TEXTURE_WRAP_T)&&param==GL_CLAMP){
  param=GL_CLAMP_TO_EDGE;
  if(atomic_fetch_add(&clamps,1)<4)fprintf(stderr,"[WC3 GLCompatibility] CLAMP -> CLAMP_TO_EDGE\n");
 }
 glTexParameteri(target,pname,param);
}
static void multiply(const GLdouble *m,const GLdouble *a,GLdouble *b){for(int r=0;r<4;r++){b[r]=0;for(int c=0;c<4;c++)b[r]+=m[c*4+r]*a[c];}}
static int rectangle(GLenum type,const void *indices,GLdouble p[5][2]){
 GLint size=0,stride=0,vtype=0,ab=0,eb=0,viewport[4];void *base=0;
 GLdouble model[16],proj[16];
 glGetIntegerv(GL_VERTEX_ARRAY_SIZE,&size);glGetIntegerv(GL_VERTEX_ARRAY_STRIDE,&stride);glGetIntegerv(GL_VERTEX_ARRAY_TYPE,&vtype);
 glGetIntegerv(GL_VERTEX_ARRAY_BUFFER_BINDING,&ab);glGetIntegerv(GL_ELEMENT_ARRAY_BUFFER_BINDING,&eb);glGetPointerv(GL_VERTEX_ARRAY_POINTER,&base);
 if(ab||eb||!base||!indices||size<2||size>4||(vtype!=GL_FLOAT&&vtype!=GL_DOUBLE))return 0;
 if(type!=GL_UNSIGNED_BYTE&&type!=GL_UNSIGNED_SHORT&&type!=GL_UNSIGNED_INT)return 0;
 if(!stride)stride=size*(vtype==GL_FLOAT?4:8);
 glGetDoublev(GL_MODELVIEW_MATRIX,model);glGetDoublev(GL_PROJECTION_MATRIX,proj);glGetIntegerv(GL_VIEWPORT,viewport);
 for(int i=0;i<5;i++){
  unsigned ix=0;if(type==GL_UNSIGNED_BYTE)ix=((const GLubyte*)indices)[i];else if(type==GL_UNSIGNED_SHORT){GLushort v;memcpy(&v,(const char*)indices+i*2,2);ix=v;}else memcpy(&ix,(const char*)indices+i*4,4);
  GLdouble v[4]={0,0,0,1},eye[4],clip[4];
  for(int k=0;k<size;k++){if(vtype==GL_FLOAT){GLfloat t;memcpy(&t,(const char*)base+(size_t)ix*stride+k*4,4);v[k]=t;}else memcpy(&v[k],(const char*)base+(size_t)ix*stride+k*8,8);}
  multiply(model,v,eye);multiply(proj,eye,clip);if(!isfinite(clip[3])||fabs(clip[3])<1e-9)return 0;
  p[i][0]=(clip[0]/clip[3]+1)*viewport[2]/2.;p[i][1]=(clip[1]/clip[3]+1)*viewport[3]/2.;
  if(!isfinite(p[i][0])||!isfinite(p[i][1]))return 0;
 }
 if(fabs(p[0][0]-p[4][0])>.5||fabs(p[0][1]-p[4][1])>.5)return 0;
 for(int i=0;i<4;i++){double dx=fabs(p[i+1][0]-p[i][0]),dy=fabs(p[i+1][1]-p[i][1]);if((dx>.5&&dy>.5)||(dx<1&&dy<1))return 0;}
 return 1;
}
static void draw(GLenum mode,GLsizei count,GLenum type,const GLvoid *indices){
 if(mode==GL_LINE_STRIP&&count==5&&!glIsEnabled(GL_TEXTURE_2D)){
  GLfloat color[4],diff[4],emission[4];GLint program=0;GLdouble points[5][2];
  glGetFloatv(GL_CURRENT_COLOR,color);glGetMaterialfv(GL_FRONT,GL_DIFFUSE,diff);glGetMaterialfv(GL_FRONT,GL_EMISSION,emission);glGetIntegerv(GL_CURRENT_PROGRAM,&program);
  int rect=rectangle(type,indices,points),isgreen=green(color)||green(diff)||green(emission);
  if(atomic_fetch_add(&rectlog,1)<12)fprintf(stderr,"[WC3 GLCompatibility] strip5 rect=%d green=%d lighting=%d program=%d color=%.2f,%.2f,%.2f diffuse=%.2f,%.2f,%.2f emission=%.2f,%.2f,%.2f\n",rect,isgreen,glIsEnabled(GL_LIGHTING),program,color[0],color[1],color[2],diff[0],diff[1],diff[2],emission[0],emission[1],emission[2]);
  if(rect&&isgreen&&!program){
   GLint mm=0,vp[4];glGetIntegerv(GL_MATRIX_MODE,&mm);glGetIntegerv(GL_VIEWPORT,vp);
   glPushAttrib(GL_ALL_ATTRIB_BITS);glDisable(GL_DEPTH_TEST);glDepthMask(GL_FALSE);glDisable(GL_STENCIL_TEST);glDisable(GL_LIGHTING);glDisable(GL_ALPHA_TEST);glDisable(GL_FOG);glDisable(GL_CULL_FACE);glDisable(GL_BLEND);glDisable(GL_COLOR_LOGIC_OP);glPolygonMode(GL_FRONT_AND_BACK,GL_FILL);glColorMask(GL_TRUE,GL_TRUE,GL_TRUE,GL_TRUE);
   glMatrixMode(GL_PROJECTION);glPushMatrix();glLoadIdentity();glOrtho(0,vp[2],0,vp[3],-1,1);glMatrixMode(GL_MODELVIEW);glPushMatrix();glLoadIdentity();glColor4f(0,1,0,1);
   glBegin(GL_QUADS);
   for(int i=0;i<4;i++){double dx=points[i+1][0]-points[i][0],dy=points[i+1][1]-points[i][1],len=hypot(dx,dy);double nx=-dy/len,ny=dx/len;glVertex2d(points[i][0]+nx,points[i][1]+ny);glVertex2d(points[i+1][0]+nx,points[i+1][1]+ny);glVertex2d(points[i+1][0]-nx,points[i+1][1]-ny);glVertex2d(points[i][0]-nx,points[i][1]-ny);}
   glEnd();glPopMatrix();glMatrixMode(GL_PROJECTION);glPopMatrix();glMatrixMode(mm);glPopAttrib();return;
  }
 }
 glDrawElements(mode,count,type,indices);
}
#define INTERPOSE(new,old) __attribute__((used)) static struct{const void *replacement,*original;} interpose_##old __attribute__((section("__DATA,__interpose")))={(const void*)(new),(const void*)(old)}
INTERPOSE(texparam,glTexParameteri);INTERPOSE(draw,glDrawElements);
__attribute__((constructor)) static void init(void){fprintf(stderr,"[WC3 GLCompatibility] experimental texture-edge and verified-green-rectangle path loaded\n");}
