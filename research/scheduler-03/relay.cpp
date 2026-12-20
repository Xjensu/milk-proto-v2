#define MMP_CHAIN_LIBRARY
#include "chain.cpp"
#include <deque>
#include <string>
using namespace std;
using Rates=array<double,3>;
struct Profile {string name; Rates a,b;};
vector<Profile> cases={
 {"slow",{5,5,5},{5,5,5}},{"fast",{24,24,24},{24,24,24}},
 {"middle",{18,5,18},{18,5,18}},{"uneven",{18,5,18},{18,2,18}},
 {"bad",{18,5,18},{3,1,3}},{"cut",{18,5,18},{18,5,18}}};
// 0 1 2 = branch A, 3 4 5 = B, 6 = common final hop
bool conflict(int i,int j,int zone){
 if(i==j||zone==2)return true;
 if(j<i)swap(i,j);
 if(j==6)return zone!=3 && (i%3==2 || (zone==1&&i%3==1));
 if(i/3==j/3)return j-i==1 || zone==1;
 return (i%3==j%3&&i%3!=1) || (zone==1 && abs(i%3-j%3)<=1);
}
struct Run{double sec;int b,peak,replay;};
Run sim(const Profile &p,const vector<double>&last,int mb,int zone,int mode,double loss,int depth=4){
 // mode 0/1 single A/B, 2 round robin, 3 pull, 4 pull with outage notice
 int n=last.size(),blocks=(mb*1000000+1023)/1024;
 deque<int> q[7]; // receiver reserves space during transfer
 deque<int> todo;
 for(int k=0;k<n;k++)todo.push_back(k);
 array<int,7> id{},dst={1,2,6,4,5,6,-1};
 vector<int> got(n);
 double end[7]={},t=0;
 int count=0,bs=0,peak=0,replay=0,turn=0;
 bool trouble=p.name=="cut",down=false,started=false;
 double scale=mb/100.;
 double from=35*scale,to=135*scale;
 while(count<n){
   for(int i=0;i<7;i++)if(end[i]&&end[i]<=t+1e-10){
      end[i]=0;
      if(i==6){assert(!got[id[i]]++);count++;}
      else {q[dst[i]].push_back(id[i]);assert((int)q[dst[i]].size()<=depth);}
   }
   if(count==n)break;
   if(trouble&&!started&&t>=from-1e-10){
      started=down=true;
      if(mode==4){
        for(int i:{3,4,5}){
          if(end[i]){todo.push_front(id[i]);end[i]=0;replay++;}
          while(!q[i].empty()){todo.push_front(q[i].front());q[i].pop_front();replay++;}
        }
      }
   }
   if(down&&t>=to-1e-10)down=false;
   // Outage blocks new starts on B. In ordinary modes already started service finishes.
   int first=turn?3:0;
   for(int i:{6,first+2,5-first,first+1,4-first,first,3-first}){
      if(end[i]||(down&&i>=3&&i<=5))continue;
      bool origin=i==0||i==3;
      if(origin){
         if(todo.empty() || (mode<2&&i!=3*mode) || (mode==2&&i!=3*(todo.front()%2)))continue;
      }else if(q[i].empty())continue;
      if(i!=6&&(int)q[dst[i]].size()>=depth)continue;
      bool ok=true;
      for(int j=0;j<7;j++)if(end[j]&&conflict(i,j,zone))ok=false;
      if(!ok)continue;
      auto &src=origin?todo:q[i];
      int k=src.front();src.pop_front();id[i]=k;
      if(origin){turn=i==0;bs+=i==3;}
      double units=i==6?last[k]:min(K,blocks-k*K)*12./(i<3?p.a[i]:p.b[i-3]);
      end[i]=t+units*8192./12e6/(1-loss);
   }
   double next=1e90;int active=0;
   for(int i=0;i<7;i++)if(end[i]){
     active++;next=min(next,end[i]);
     for(int j=0;j<i;j++)assert(!end[j]||!conflict(i,j,zone));
   }
   peak=max(peak,active);
   if(trouble&&!started)next=min(next,from);
   if(down)next=min(next,to);
   assert(next>t&&next<1e89);t=next;
 }
 assert(accumulate(got.begin(),got.end(),0)==n);
 return {t,bs,peak,replay};
}
int main(int argc,char**argv){
 int trials=argc>1?atoi(argv[1]):5;
 static Lookup table(prior);
 cout<<"mb,seed,profile,zone,policy,overhead,seconds,b_sent,peak,replay,last_s\n"<<setprecision(12);
 for(int mb:{10,100})for(int seed=7200000;seed<7200000+trials;seed++){
  mt19937 rng(seed);vector<double> last;
  for(int rem=(mb*1000000+1023)/1024;rem>0;rem-=K){
    Tape t;t.generate(rng,prior,0.,0.);Outcome results[P]{};
    execute(t,table,min(K,rem),.25,2.,results);last.push_back(results[5].cost);
  }
  for(auto &p:cases)for(int z=0;z<4;z++)for(int m=0;m<5;m++){
    if(m==4&&p.name!="cut")continue;
    for(double tax:{0.,.05}){
      if(tax&&m!=3)continue;
      auto r=sim(p,last,mb,z,m,tax);
      if(m==0&&z<3)assert(abs(r.sec-chain(last,4,z+1,p.a,mb).time*8192/12e6)<1e-5);
      cout<<mb<<','<<seed<<','<<p.name<<','<<z<<','<<m<<','<<tax<<','<<r.sec<<','<<r.b<<','<<r.peak<<','<<r.replay<<','<<accumulate(last.begin(),last.end(),0.)*8192/12e6<<'\n';
    }
  }
 }
}
