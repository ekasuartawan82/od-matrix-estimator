# APILL Computational Engine

## PKJICalculator

Implements PKJI 2023 formulas for signalized intersection analysis.

### Formulas Implemented
- **Base Saturation Flow**: $S_0 = 600 \times W_e$
- **Adjusted Saturation Flow**: $S = S_0 \times F_{CS} \times F_{SF} \times F_G \times F_P \times F_{RT} \times F_{LT}$
- **Capacity**: $C = S \times (g/c)$
- **Degree of Saturation**: $DS = Q/C$
- **Delay (Webster)**: $d \approx \frac{0.9 c (1-g/c)^2}{2(1 - g/c \times DS)} + \frac{DS^2}{2q(1-DS)}$
- **Queue Length**: $NQ = NQ_{avg} + 2.67\sqrt{NQ_{avg}}$
- **Level of Service (LOS)**: Based on average delay (A-F)

### Validation Status (Day 7)
- **Unit tests**: 70+ tests passed (inclusive of saturation flow tests)
- **Coverage**: >97% coverage of implemented methods
- **Reference**: Pedoman Kapasitas Jalan Indonesia (PKJI) 2023
- **Next Steps**: Day 8 Validation with MCD Sanur Case
