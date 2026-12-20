// Time-varying conditional loss profiles. Historical estimates only.
// Discretized policy, 4 arm comparisons plus several controls. No extra probe packets.
#define main file_entry
#include "file.cpp"
#undef main
const int BINS=101;
double gain[BINS][K+1][H+1],slope[BINS][K+1][H+1];
void build(){
    for(int z=0;z<=100;z++){
        double q=z*.01;
        double pmf[H+1]={1};
        for(int t=0;t<=H;t++){
            double v=0;
            for(int d=0;d<=K;d++){
                if(d)v+=pmf[d-1];
                slope[z][d][t]=q*v;
                gain[z][d][t]=t==0?0:gain[z][d][t-1]+slope[z][d][t-1];
            }
            if(t<H)for(int j=t+1;j>=0;j--)
                pmf[j]=(1-q)*pmf[j]+(j?pmf[j-1]*q:0.);
        }
    }
}
int choose(Rate q,Rate u,int k,double f){
    Row c;
    for(int i=0;i<N;i++)c[i]=int(q[i]*100+.5);
    int l=0,r=H;
    while(l<r){
        int m=(l+r)/2;
        double s=0;
        for(int i=0;i<N;i++)s+=slope[c[i]][k][m]*u[i];
        if(s>1+1.e-12)l=m+1;else r=m;
    }
    double value=0;
    for(int i=0;i<N;i++)value+=gain[c[i]][k][l]*u[i];
    return value>l+f+1e-12?l:0;
}
struct Device{
    Rate estimated=prior;
    double cost=0;
    int last=0,starts=0,updates=0;
    int age=0;
    void play(int x,Rate u,int k,const Tape& t,double f){
        starts+=(last==0)!=(x==0);
        last=x;
        cost+=x+(x?f:0);
        age++;
        for(int i=0;i<N;i++){
            int got=t.prefix[x][i];
            cost+=max(0,k-got)*u[i];
            if(x){
                // Total packet count, including excess rank. Feedback at generation end.
                double seen=double(got)/x;
                estimated[i]=.65*estimated[i]+.35*seen;
            }else if(age>=8)estimated[i]=.9*estimated[i]+.1*prior[i];
        }
        if(x){age=0;updates++;}
    }
};
struct Regime{Rate q,u;};
Regime state(int s){
    Regime z{prior,{}};
    if(s==0)z.u.fill(.25);
    if(s==1){z.u.fill(.0875);z.q.fill(.95);}
    if(s==2){z.u={.24,.25,.28,.33,.39,.47,.8,1.35};z.q={.98,.95,.91,.86,.8,.75,.67,.63};}
    if(s==3){z.u.fill(.18);z.q.fill(.56);}
    if(s==4){z.u.fill(.65);z.q.fill(.99);}
    return z;
}
#ifndef NO_ONLINE_CLI
int main(int argc,char **argv){
    int n=argc>1?atoi(argv[1]):200;
    const char *names[]={"individual","fixed64","fixed68","fixed76","fixed88","threshold68","online","known_profile","oracle_fixed_file"};
    build();
    cout<<"seed,change,delay,policy,cost,toggles,reports\n";
    for(double change:{.0,.025,.2,.7})for(int trial=0;trial<n;trial++){
        unsigned seed=12100000+trial;
        mt19937 rng(seed);
        auto uni=[&](){return rng()/4294967296.;};
        Device m[3][9];
        int regime=trial%5;
        double hindsight[H+1]={};
        Rate past[17];
        for(auto &p:past)p.fill(.25);
        int g=0;
        for(int rem=97657;rem>0;rem-=K,g++){
            if(g&&uni()<change)regime=(regime+1+int(uni()*4))%5;
            auto real=state(regime);
            Tape tape;tape.generate(rng,real.q,0.,0.);
            int k=min(rem,K);double f=2;
            for(int x=0;x<=H;x++){
                hindsight[x]+=x+(x?f:0);
                for(int i=0;i<N;i++)
                    hindsight[x]+=max(0,k-tape.prefix[x][i])*real.u[i];
            }
            for(int i=0;i<N;i++)past[g%17][i]=real.u[i]*(.90+.20*uni());
            for(int j=0;j<3;j++){
                int lag=(j==0?0:j==1?1:16);
                Rate est=past[(g+17-lag)%17];
                auto &d=m[j];
                for(int p=0;p<8;p++){
                    int x=0;
                    if(p==1)x=64;
                    if(p==2)x=68;
                    if(p==3)x=76;
                    if(p==4)x=88;
                    if(p==5){
                        double v=inner_product(est.begin(),est.end(),d[p].estimated.begin(),0.);
                        x=(v>1+f/k?68:0);
                    }
                    if(p<6)x=min(x,int(ceil(x*k/64.)));
                    if(p==6)x=choose(d[p].estimated,est,k,f);
                    if(p==7)x=choose(real.q,real.u,k,f);
                    d[p].play(x,real.u,k,tape,f);
                }
            }
        }
        for(int j=0;j<3;j++){
            m[j][8].cost=*min_element(hindsight,hindsight+H+1);
            for(int p=0;p<9;p++)
                printf("%u,%.3f,%d,%s,%.6f,%d,%d\n",seed,change,j==0?0:j==1?1:16,names[p],m[j][p].cost,m[j][p].starts,m[j][p].updates);
        }
    }
    return 0;
}
#endif
