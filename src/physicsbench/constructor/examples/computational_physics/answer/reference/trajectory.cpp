// Two nearby trajectories with periodic renormalization, in the co-rotating frame.
#include <array>
#include <cmath>
#include <complex>
#include <cstdlib>
#include <iomanip>
#include <iostream>
using Complex = std::complex<double>;
using State = std::array<Complex, 8>;

State velocity(const State& z, double ci, double spread) {
    Complex sum = 0.;
    for (auto value : z) sum += value;
    State result;
    for (int j = 0; j < 8; ++j) {
        double growth = 0.01 + j * spread / 7.;
        result[j] = (growth - 0.01 * std::norm(z[j])) * z[j]
                    + Complex(ci / 4., ci) * (sum - 8. * z[j]);
    }
    return result;
}
State add(const State& z, const State& change, double factor) {
    State result;
    for (int j = 0; j < 8; ++j) result[j] = z[j] + factor * change[j];
    return result;
}
void step(State& z, double ci, double spread, double dt) {
    auto a = velocity(z, ci, spread);
    auto b = velocity(add(z, a, dt / 2.), ci, spread);
    auto c = velocity(add(z, b, dt / 2.), ci, spread);
    auto d = velocity(add(z, c, dt), ci, spread);
    for (int j = 0; j < 8; ++j) z[j] += dt * (a[j]+2.*b[j]+2.*c[j]+d[j])/6.;
}
int main(int argc, char** argv) {
    if (argc != 4) return 2;
    double ci = std::atof(argv[1]), spread = std::atof(argv[2]), dt = std::atof(argv[3]);
    State z;
    for (auto& v : z) {
        double x,y;
        if (!(std::cin >> x >> y)) return 2;
        v = Complex(x,y);
    }
    for (int i=0; i<std::lround(20000/dt); ++i) step(z,ci,spread,dt);
    const double separation=1.e-6;
    State nearby=z;
    nearby[0]+=separation;
    double sum=0;
    int interval=std::lround(0.2/dt);
    for (int epoch=0; epoch<50000; ++epoch) {
        for (int j=0; j<interval; ++j) {
            step(z,ci,spread,dt);
            step(nearby,ci,spread,dt);
        }
        double norm2=0;
        for (int j=0;j<8;++j) norm2+=std::norm(nearby[j]-z[j]);
        double norm=std::sqrt(norm2);
        sum+=std::log(norm/separation);
        for (int j=0;j<8;++j) nearby[j]=z[j]+(nearby[j]-z[j])*(separation/norm);
    }
    std::cout<<std::setprecision(14)<<sum/(50000*interval*dt)<<"\n";
}
