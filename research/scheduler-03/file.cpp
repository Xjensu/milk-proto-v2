// Full file experiment. One unit = one group attempt. Same tapes within a file.
// Fresh parity only, no early receiver caches, all 8 readers admitted.
// Perfect cost of reliable unicast u per innovative symbol incl. its ACK.
// A rank poll of all 8 costs f. Final application receipts excluded equally.
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <numeric>
#include <random>
using namespace std;
constexpr int N=8,K=64,H=191,P=8;
using Row=array<int,N>;
using Rate=array<double,N>;
Rate prior={.98,.97,.95,.93,.90,.86,.79,.68};
struct Lookup{
    double gain[N][K+1][H+1],slope[N][K+1][H+1];
    Rate q;
    Lookup(Rate q):q(q){
        for(int i=0;i<N;i++){
            double pmf[H+1]={1};
            for(int t=0;t<=H;t++){
                double sum=0.;
                for(int d=0;d<=K;d++){
                    if(d)sum+=pmf[d-1];
                    slope[i][d][t]=sum*q[i];
                    gain[i][d][t]=t==0?0:gain[i][d][t-1]+slope[i][d][t-1];
                }
                if(t<H) for(int j=t+1;j>=0;j--)
                    pmf[j]=(1-q[i])*pmf[j]+(j?pmf[j-1]*q[i]:0.);
            }
        }
    }
    int forecast(const Row &d,int limit,double u,double f){
        int l=0,r=limit;
        while(l<r){
            int m=(l+r)/2;
            double val=0;
            for(int i=0;i<N;i++)val+=slope[i][d[i]][m];
            if(val*u>1+1e-12)l=m+1;else r=m;
        }
        double benefit=0;
        for(int i=0;i<N;i++)benefit+=gain[i][d[i]][l];
        return benefit*u-l>f+1e-12?l:0;
    }
    int safe(const Row &d,double u){
        Row a=d;
        sort(a.begin(),a.end(),greater<int>());
        for(int x:a)if(x>0){
            double value=0;
            for(int i=0;i<N;i++)if(d[i]>=x)value+=q[i];
            if(value*u>1+1e-12)return x;
        }
        return 0;
    }
};
struct Tape{
    int prefix[H+1][N];
    void generate(mt19937 &gen,Rate actual,double rho,double beta){
        memset(prefix[0],0,sizeof(prefix[0]));
        int prev=0;
        auto draw=[&](){return gen()/4294967296.;};
        for(int t=0;t<H;t++){
            bool keep=draw()<beta,common=draw()<rho;
            double shared=draw();
            int mask=0;
            for(int i=0;i<N;i++){
                double sample=draw();
                if((common?shared:sample)<actual[i])mask|=1<<i;
            }
            if(keep&&t)mask=prev;
            prev=mask;
            for(int i=0;i<N;i++)prefix[t+1][i]=prefix[t][i]+((mask>>i)&1);
        }
    }
};
const char *names[]={"unicast","mds_all","feedback1","safe","one_batch","adaptive","safe_cost","clairvoyant"};
struct Outcome{
    long group=0,uni=0,polls=0;double cost=0;
    void add(int m,int a,int b,double u,double f){
        group+=m;uni+=a;polls+=b;cost+=m+a*u+b*f;
    }
};
void execute(Tape &t,Lookup &table,int k,double u,double f,Outcome *res){
    for(int p=0;p<P;p++){
        if(p==0){res[p].add(0,N*k,0,u,f);continue;}
        if(p==7){
            double best=N*k*u;int bx=0,bu=N*k;
            for(int x=1;x<=H;x++){
                int total=0;
                for(int i=0;i<N;i++)total+=max(0,k-t.prefix[x][i]);
                // Optimistic pathwise bound under this accounting (one final poll).
                if(x+total*u+f<best){best=x+total*u+f;bx=x;bu=total;}
                if(!total||x>=best)break;
            }
            res[p].add(bx,bu,bx>0,u,f);
            continue;
        }
        Row d; d.fill(k);
        int x=0,a=0;
        while(x<H){
            int next=0;
            if(p==1)next=*max_element(d.begin(),d.end());
            if(p==2)next=table.safe(d,u)>0;
            if(p==3)next=table.safe(d,u);
            if(p==4)next=x?0:table.forecast(d,H,u,f);
            if(p==5)next=table.forecast(d,H-x,u,f);
            if(p==6){
                next=table.safe(d,u);
                double value=0;
                for(int i=0;i<N;i++)if(d[i]>=next)value+=table.q[i]*u;
                if(next*(value-1)<=f+1.e-12)next=0;
            }
            if(!next)break;
            x=min(H,x+next);a++;
            for(int i=0;i<N;i++)d[i]=max(0,k-t.prefix[x][i]);
        }
        res[p].add(x,accumulate(d.begin(),d.end(),0),a,u,f);
    }
}
int main(int argc,char**argv){
    int samples=argc>1?atoi(argv[1]):100;
    int MB=argc>2?atoi(argv[2]):10;
    int offset=argc>3?atoi(argv[3]):4000000;
    const char* scene[]={"stable","bursty","reversed","equal","collapse","recovery","common"};
    static Lookup table(prior);
    cout<<"scene,MB,seed,u,f,policy,group,individual,polls,cost\n";
    for(int sc=0;sc<7;sc++)for(int s=0;s<samples;s++){
        int seed=offset+s;
        mt19937 rng(seed);
        Outcome totals[5][3][P]{};
        double us[]={.1,.15,.25,.5,1.0};
        double fs[]={0.,2.,8.};
        int remaining=(MB*1000000+1023)/1024;
        int g=0;
        for(;remaining>0;remaining-=K,g++){
            Rate actual=prior;
            if(sc==2)reverse(actual.begin(),actual.end());
            if(sc==3)actual.fill(.9);
            if(sc==4)actual.fill(.55);
            if(sc==5)actual.fill(.995);
            Tape t;t.generate(rng,actual,sc==6?1.:0.,sc==1?.75:0.);
            for(int a=0;a<5;a++)for(int b=0;b<3;b++){
                execute(t,table,min(K,remaining),us[a],fs[b],totals[a][b]);
            }
        }
        for(int a=0;a<5;a++)for(int b=0;b<3;b++){
            auto &v=totals[a][b];
            for(int j=0;j<P;j++){
                assert(v[j].cost+1e-6>=v[7].cost);
                auto &r=v[j];
                printf("%s,%d,%d,%.2f,%.2f,%s,%ld,%ld,%ld,%.6f\n",scene[sc],MB,seed,us[a],fs[b],names[j],r.group,r.uni,r.polls,r.cost);
            }
        }
    }
    return 0;
}
