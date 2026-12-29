"""Compile the actual Beamos check and AP stun reporter against a minimal engine."""
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def fragment(text, start, end):
    a = text.index(start)
    return text[a:text.index(end, a)]


def test_beamos_eye():
    vm = (ROOT / 'src/overlays/actors/ovl_En_Vm/z_en_vm.c').read_text()
    souls = (ROOT / 'soh/Enhancements/randomizer/MegaSouls.cpp').read_text()
    report = fragment(souls, "static int64_t PendingStun(", 'extern "C" bool MegaSoul_IsEnemyDefeatLocationPending')
    health = fragment(vm, "static s32 EnVm_InterceptedEyeShot(", "void EnVm_Update(")
    health = re.sub(r'\bthis\b', 'self', health)
    code = r"""
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
using f32=float;
using s32=int;
using Vec3f=struct Vec {float x,y,z;};
#define DOTXYZ(a,b) ((a).x*(b).x+(a).y*(b).y+(a).z*(b).z)
void Math_Vec3f_Sum(Vec3f*a, Vec3f*b, Vec3f*c){*c={a->x+b->x,a->y+b->y,a->z+b->z};}
void Math_Vec3f_Diff(Vec3f*a, Vec3f*b, Vec3f*c){*c={a->x-b->x,a->y-b->y,a->z-b->z};}
void Math_Vec3f_Scale(Vec3f*a,float t){a->x*=t;a->y*=t;a->z*=t;}
void Math3D_Vec3f_Cross(Vec3f*a, Vec3f*b, Vec3f*c){
 *c={a->y*b->z-a->z*b->y,a->z*b->x-a->x*b->z,a->x*b->y-a->y*b->x};
}
enum {ACTOR_EN_ARROW=0x16, COLSHAPE_QUAD=3, AT_TYPE_PLAYER=8, DMG_SLINGSHOT=4,
      DMG_ARROW=0x20, AC_HIT=2, ACTOR_EN_BOM=0x10, BOMB_BODY=0};
struct Actor {int id;struct {int health;} colChkInfo;};
struct Collider { Actor* actor; int shape,atFlags,acFlags; };
struct Info {Collider* acHit;Info* acHitInfo;struct {int dmgFlags;} toucher;};
struct ColliderQuad {Collider base; Info info;struct {Vec3f quad[4];} dim;};
struct ColliderCylinder {Collider base;Info info;};
struct EnVm {Actor actor; int unk_21C; Vec3f beamPos1,beamPos2; ColliderCylinder colliderCylinder; ColliderQuad colliderQuad2;};
struct PlayState {};
struct EnBom {int timer;};
struct EnemyDefeatIdentity {int placementIndex; int64_t locationId;};
EnemyDefeatIdentity placement{384,9800385};
bool active=true,canInteract=true,pending=true,explosive=false,LINK_IS_CHILD=true,IS_RANDO=true;
int mode=2,stuns=0,reports=0,deaths=0;
int64_t reported=0;
struct ObjectExtension {
 static ObjectExtension GetInstance(){return {};}
 template<typename T> T* Get(const Actor*){return &placement;}
};
bool HasRequiredEnemySoul(const Actor*){return canInteract;}
bool IsSkulltulaSoulLocked(const Actor*){return false;}
bool Archipelago_IsCurrentSaveActive(){return active;}
bool Archipelago_CurrentWorldPending(int64_t){return pending;}
void Archipelago_ReportLocation(int64_t id){++reports;reported=id;pending=false;}
#define CVarGetInteger(k,d) (::mode)
#define Actor_GetCollidedExplosive(p,c) (explosive ? (void*)1 : nullptr)
#define osSyncPrintf(...)
#define Actor_SetColorFilter(...)
#define Actor_Spawn(...) nullptr
void EnVm_SetupDie(EnVm*){++deaths;}
void EnVm_SetupStun(EnVm* e){e->unk_21C=2;++stuns;}
""" + report + health + r"""
// Centred on the head pivot. The real small Beamos has scale 0.01.
Vec3f transform(float x,float y,float z,float yaw,float pitch) {
 float h=y*std::sin(pitch)+z*std::cos(pitch);
 return {1123+x*std::cos(yaw)+h*std::sin(yaw), 65+y*std::cos(pitch)-z*std::sin(pitch),
         -3021-x*std::sin(yaw)+h*std::cos(yaw)};
}
int main() {
 int cases=0;
 for(float yaw : {0.f,1.57f,3.14f,4.7f}) for(float pitch : {0.f,0.48f}) {
  for(int dmg : {DMG_SLINGSHOT,DMG_ARROW}) for(int i=0;i<16;++i) {
   active=i!=6; canInteract=i!=7; pending=i!=8; mode=i==9?0:i==10?1:2;
   LINK_IS_CHILD=i!=10 && i!=11;
   explosive=i==12;
   stuns=reports=deaths=0;
   EnVm e{};e.actor.colChkInfo.health=1;
   e.beamPos1=transform(0,0,0,yaw,pitch);
   e.beamPos2=transform(0,0,16,yaw,pitch);
   auto* eye=e.colliderQuad2.dim.quad;
   for(int j=0;j<4;j++) eye[j]=transform(j<2?10:-10,j%2?7:-7,j<2?20:15,yaw,pitch);
   Actor a{ACTOR_EN_ARROW}; ColliderQuad shot{};
   shot.base={&a,COLSHAPE_QUAD,AT_TYPE_PLAYER,0};
   shot.info.toucher.dmgFlags=i==5?1:dmg;
   e.colliderCylinder.info.acHit=&shot.base;
   e.colliderCylinder.info.acHitInfo=&shot.info;
   e.colliderCylinder.base.acFlags=i==14?0:AC_HIT;
   if(i==13)e.colliderQuad2.base.acFlags=AC_HIT;
   if(i==15)e.unk_21C=2;
   for(int j=0;j<4;++j){
    float z=j<2?(i==0?25.f:i==4?32.f:-5.f):70.f;
    shot.dim.quad[j]=transform(i==1?16:0,(i==2?-18.f:0)+(j%2?4.f:-4.f),i==3?-z:z,yaw,pitch);
   }
   EnVm_CheckHealth(&e,nullptr);
   const bool accepted=i==0||i==10||i==11||i==13;
   if(stuns!=int(accepted)||reports!=int(accepted)) fprintf(stderr, "case %d yaw %f pitch %f dmg %d stuns %d reports %d expected %d\n",i,yaw,pitch,dmg,stuns,reports,accepted);
   assert(stuns==int(accepted) && reports==int(accepted));
   assert(deaths==int(explosive));
   if(accepted) {
    assert(reported==(i==11?79900385:9900385));
    assert(e.actor.colChkInfo.health==1);
    EnVm_CheckHealth(&e,nullptr);
    assert(stuns==1 && reports==1);
   }
   ++cases;
  }
 }
 printf("PASS %d Beamos hit, rejection and receipt scenarios\n", cases);
}
"""
    with tempfile.TemporaryDirectory() as folder:
        src = Path(folder) / "beamos.cpp"
        src.write_text("#include <initializer_list>\n" + code)
        exe = Path(folder) / "beamos"
        subprocess.run(["g++", "-std=c++20", "-O2", str(src), "-o", str(exe)], check=True)
        subprocess.run([str(exe)], check=True)


if __name__ == "__main__":
    test_beamos_eye()
