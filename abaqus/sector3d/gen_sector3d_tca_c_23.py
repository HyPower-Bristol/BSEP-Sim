import sys, math, os
PARAMS = {
 't': 0.8,
 'clo': 1.0,
 'cw': 1.77465119,
 'R': 0.2,
 'alpha': 65.0,
 'N': 9,
 'x0': -25.0,
 'dxt': 0.5,
 'rh': [17.5409, 17.2762, 16.9876, 16.6989, 16.4102, 16.1215, 15.8329, 15.5442, 15.2555, 14.9668, 14.6782, 14.3895,
  14.1008, 13.8121, 13.5235, 13.2348, 12.9461, 12.6574, 12.373, 12.0999, 11.8379, 11.5867, 11.346, 11.1156,
  10.8953, 10.6847, 10.4838, 10.2923, 10.1101, 9.93698, 9.7728, 9.61742, 9.47072, 9.33257, 9.20286, 9.08149,
  8.96837, 8.86341, 8.76652, 8.67764, 8.59671, 8.52366, 8.45843, 8.40098, 8.35128, 8.30929, 8.27496, 8.24829,
  8.22926, 8.21784, 8.21402, 8.25412, 8.37764, 8.58955, 8.82284, 9.05442, 9.28429, 9.51245, 9.73892, 9.96371,
  10.1868, 10.4083, 10.628, 10.8461, 11.0626, 11.2774, 11.4906, 11.7022, 11.9121, 12.1204, 12.3271, 12.5323,
  12.7358, 12.9378, 13.1381, 13.3369, 13.5342, 13.7299, 13.924, 14.1166, 14.3076, 14.4972, 14.6852, 14.8717,
  15.0566, 15.2401, 15.4221, 15.6026, 15.7816, 15.9591, 16.1351, 16.3097, 16.4829, 16.6545, 16.8248, 16.9936,
  17.1609, 17.3268, 17.4913, 17.6544, 17.8161],
 'hh': [3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 2.9729, 2.8968, 2.8208, 2.7447, 2.6686, 2.5925, 2.5164, 2.4403, 2.3642, 2.2881,
  2.212, 2.1359, 2.0599, 1.9838, 1.9077, 1.8316, 1.7555, 1.6794, 1.6033, 1.5272, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5,
  1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5,
  1.5, 1.5, 1.5, 1.5326, 1.6087, 1.6848, 1.7609, 1.837, 1.9131, 1.9892, 2.0653, 2.1413, 2.2174, 2.2935, 2.3696,
  2.4457, 2.5218, 2.5979, 2.674, 2.7501, 2.8261, 2.9022, 2.9783, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0,
  3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0],
 'hg': [1567.0, 1608.0, 1655.0, 1704.0, 1758.0, 1814.0, 1873.0, 1935.0, 1999.0, 2066.0, 2137.0, 2212.0, 2291.0,
  2375.0, 2464.0, 2558.0, 2657.0, 2763.0, 2874.0, 2988.0, 3103.0, 3221.0, 3340.0, 3461.0, 3583.0, 3704.0,
  3826.0, 3948.0, 4069.0, 4188.0, 4306.0, 4422.0, 4536.0, 4648.0, 4756.0, 4860.0, 4960.0, 5057.0, 5147.0,
  5232.0, 5309.0, 5382.0, 5447.0, 5503.0, 5551.0, 5592.0, 5625.0, 5648.0, 5661.0, 5670.0, 5672.0, 5597.0,
  5420.0, 5157.0, 4900.0, 4668.0, 4456.0, 4258.0, 4072.0, 3899.0, 3740.0, 3591.0, 3452.0, 3323.0, 3202.0,
  3088.0, 2981.0, 2881.0, 2787.0, 2698.0, 2614.0, 2534.0, 2459.0, 2388.0, 2320.0, 2256.0, 2196.0, 2138.0,
  2084.0, 2033.0, 1984.0, 1937.0, 1893.0, 1850.0, 1809.0, 1770.0, 1732.0, 1696.0, 1661.0, 1628.0, 1595.0,
  1562.0, 1531.0, 1501.0, 1472.0, 1446.0, 1421.0, 1397.0, 1373.0, 1351.0, 1329.0],
 'pg': [5.8397, 5.8358, 5.8313, 5.8263, 5.8209, 5.815, 5.8085, 5.8014, 5.7935, 5.7848, 5.7752, 5.7646, 5.7528,
  5.7396, 5.7249, 5.7084, 5.6899, 5.669, 5.6457, 5.6204, 5.5929, 5.5631, 5.5309, 5.4961, 5.4586, 5.4183, 5.375,
  5.3285, 5.2789, 5.2259, 5.1694, 5.1094, 5.0458, 4.9785, 4.9075, 4.8327, 4.7542, 4.672, 4.5861, 4.4965, 4.4035,
  4.3072, 4.2076, 4.105, 3.9996, 3.8917, 3.7814, 3.6691, 3.5551, 3.4397, 3.323, 2.9414, 2.5566, 2.1812, 1.899,
  1.6849, 1.5127, 1.3696, 1.248, 1.1432, 1.0518, 0.97128, 0.89981, 0.83597, 0.77863, 0.72686, 0.67993, 0.63722,
  0.59821, 0.56246, 0.52962, 0.49935, 0.47139, 0.44551, 0.42149, 0.39916, 0.37836, 0.35895, 0.34081, 0.32382,
  0.30788, 0.29292, 0.27886, 0.26561, 0.25312, 0.24133, 0.23019, 0.21965, 0.20967, 0.20021, 0.19123, 0.1827,
  0.1746, 0.16688, 0.15954, 0.15254, 0.14586, 0.13949, 0.1334, 0.12758, 0.12201],
 'T0': 2772.71138,
 'zed': [-25.0, -14.0, -7.0, -3.0, 0.0, 3.0, 7.0, 14.0, 25.0],
 'ss': [[12748.2, 324.742, 7.29752], [20023.0, 320.118, 7.33106], [19764.7, 317.078, 7.45922], [19285.9, 315.123,
  7.54465], [18874.6, 313.426, 7.61888], [16102.5, 311.419, 7.73718], [11069.5, 308.634, 7.85747], [7614.05,
  304.736, 7.9215]],
 'tt': [0.0, 0.1, 0.2, 0.25, 0.3, 0.35, 0.4, 0.45, 0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 1.0, 1.1,
  1.2, 1.3, 1.4, 1.5, 1.6, 1.7, 1.8, 1.9, 2.0, 2.1, 2.2, 2.6, 3.0, 3.4, 3.8, 4.2, 4.6, 5.0, 5.4, 5.5, 5.6, 5.7,
  5.8, 5.9, 6.0, 6.1, 6.2, 6.3, 6.4, 6.5, 6.6, 6.7, 7.0, 7.4, 7.7, 8.7, 307.7],
 'fh': [0.0, 0.0, 0.0, 0.1651, 0.1757, 0.191, 0.2204, 0.2842, 0.8042, 0.882, 0.9261, 0.9534, 0.9769, 0.9825, 0.9933,
  1.0, 1.009, 1.014, 1.011, 1.009, 1.006, 1.003, 1.001, 0.9997, 0.9996, 0.9949, 0.9981, 0.9971, 0.9992, 0.9925,
  0.9903, 0.9992, 0.9984, 0.9994, 1.001, 1.0, 1.0, 0.9974, 1.001, 0.995, 0.9538, 0.8394, 0.7391, 0.5531, 0.4364,
  0.3217, 0.2721, 0.239, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
 'ft0': [2772.7, 2772.7, 2772.7, 3084.9, 3060.2, 3035.8, 3013.1, 3033.1, 3009.8, 3054.3, 2961.8, 3041.0, 3034.1,
  3031.3, 3008.9, 2974.9, 2949.0, 2934.9, 2952.1, 2935.3, 2897.4, 2868.2, 2823.7, 2799.7, 2744.6, 2768.2,
  2724.4, 2742.5, 2724.6, 2824.1, 2839.8, 2784.8, 2773.0, 2764.2, 2780.0, 2774.2, 2774.2, 2808.6, 2766.8,
  2776.1, 2578.8, 1977.7, 1150.6, 1121.5, 1121.5, 1121.5, 1121.5, 1138.4, 2772.7, 2772.7, 2772.7, 2772.7,
  2772.7, 2772.7, 2772.7, 2772.7, 2772.7],
 'pn': [0.0112, 0.03239, 0.09242, 0.1053, 0.1148, 0.1278, 0.1531, 0.2101, 0.772, 0.8638, 0.9206, 0.9534, 0.9833,
  0.9905, 1.005, 1.014, 1.024, 1.03, 1.026, 1.023, 1.018, 1.011, 1.006, 1.002, 0.9965, 0.9931, 0.9926, 0.9933,
  0.994, 0.9947, 0.9933, 0.9998, 0.998, 0.9983, 1.002, 1.0, 1.0, 0.9996, 1.0, 0.9939, 0.9234, 0.7231, 0.5041,
  0.3452, 0.2567, 0.1753, 0.1422, 0.1221, 0.09468, 0.07599, 0.06726, 0.06666, 0.05082, 0.02613, 0.001142, 0.0,
  0.0],
 'tb': [[293.15, 293.15, 293.15, 293.18, 293.55, 294.2, 294.91, 295.64, 296.54, 298.52, 301.23, 303.95, 306.46,
  308.7, 310.6, 312.14, 313.42, 314.67, 315.78, 317.48, 318.75, 319.8, 320.45, 321.06, 321.48, 321.79, 321.83,
  322.18, 322.43, 322.69, 323.05, 324.1, 324.41, 324.99, 325.34, 325.15, 325.36, 325.53, 325.3, 325.37, 325.22,
  324.21, 321.08, 317.29, 314.13, 311.64, 305.6, 298.94, 302.53, 306.2, 309.82, 313.3, 322.76, 333.5, 340.46,
  293.15, 293.15], [293.15, 293.15, 293.15, 293.18, 293.55, 294.13, 294.77, 295.42, 296.24, 298.06, 300.45,
  302.78, 304.91, 306.8, 308.4, 309.7, 310.75, 311.74, 312.68, 314.07, 315.13, 315.99, 316.52, 317.03, 317.43,
  317.71, 317.74, 318.06, 318.31, 318.47, 318.83, 319.83, 320.16, 320.76, 321.09, 320.91, 321.11, 321.25,
  321.07, 321.12, 321.0, 320.21, 317.5, 314.22, 311.45, 309.15, 303.17, 297.5, 301.4, 305.58, 309.57, 313.31,
  323.27, 334.2, 341.07, 293.15, 293.15], [293.15, 293.15, 293.15, 293.18, 293.48, 293.96, 294.49, 295.04,
  295.72, 297.2, 299.13, 301.11, 302.86, 304.49, 305.9, 307.03, 307.98, 308.84, 309.71, 310.99, 312.01, 312.83,
  313.38, 313.9, 314.35, 314.67, 314.73, 315.06, 315.34, 315.43, 315.78, 316.78, 317.15, 317.75, 318.05, 317.92,
  318.1, 318.23, 318.09, 318.12, 318.05, 317.46, 315.27, 312.47, 310.04, 307.88, 301.86, 297.24, 301.34, 305.63,
  309.68, 313.63, 324.15, 335.66, 342.82, 293.15, 293.15], [293.15, 293.15, 293.15, 293.17, 293.42, 293.82,
  294.27, 294.73, 295.32, 296.54, 298.12, 299.85, 301.36, 302.81, 304.09, 305.13, 306.03, 306.8, 307.63, 308.87,
  309.87, 310.69, 311.27, 311.8, 312.31, 312.66, 312.75, 313.08, 313.38, 313.43, 313.77, 314.77, 315.18, 315.77,
  316.06, 315.95, 316.13, 316.24, 316.14, 316.15, 316.11, 315.67, 313.86, 311.4, 309.2, 307.13, 301.1, 297.14,
  301.3, 305.59, 309.64, 313.65, 324.3, 336.01, 343.3, 293.15, 293.15], [293.15, 293.15, 293.15, 293.17, 293.36,
  293.68, 294.04, 294.43, 294.92, 295.89, 297.16, 298.64, 299.94, 301.23, 302.42, 303.39, 304.25, 304.96,
  305.77, 306.97, 307.98, 308.8, 309.41, 309.96, 310.51, 310.89, 311.01, 311.34, 311.66, 311.68, 312.0, 313.0,
  313.44, 314.03, 314.3, 314.23, 314.39, 314.5, 314.42, 314.42, 314.42, 314.11, 312.65, 310.51, 308.51, 306.52,
  300.48, 297.09, 301.16, 305.39, 309.41, 313.25, 323.5, 334.81, 341.92, 293.15, 293.15], [293.15, 293.15,
  293.15, 293.16, 293.29, 293.52, 293.79, 294.09, 294.47, 295.16, 296.07, 297.26, 298.32, 299.44, 300.5, 301.4,
  302.21, 302.85, 303.62, 304.78, 305.79, 306.62, 307.26, 307.83, 308.43, 308.84, 308.99, 309.32, 309.67,
  309.64, 309.96, 310.95, 311.43, 312.02, 312.27, 312.23, 312.38, 312.47, 312.44, 312.42, 312.45, 312.3, 311.24,
  309.47, 307.69, 305.8, 299.76, 297.02, 301.02, 305.19, 309.18, 312.84, 322.67, 333.6, 340.55, 293.15, 293.15],
  [293.15, 293.15, 293.15, 293.16, 293.22, 293.36, 293.54, 293.74, 293.99, 294.38, 294.92, 295.76, 296.48,
  297.3, 298.11, 298.87, 299.57, 300.09, 300.77, 301.8, 302.75, 303.53, 304.19, 304.76, 305.41, 305.84, 306.04,
  306.38, 306.75, 306.67, 306.97, 307.97, 308.49, 309.09, 309.3, 309.31, 309.45, 309.53, 309.54, 309.5, 309.58,
  309.61, 309.03, 307.7, 306.27, 304.5, 298.54, 296.96, 301.15, 305.34, 309.39, 313.17, 323.4, 335.03, 342.57,
  293.15, 293.15], [293.15, 293.15, 293.15, 293.15, 293.18, 293.24, 293.34, 293.45, 293.59, 293.75, 293.98,
  294.48, 294.87, 295.37, 295.9, 296.44, 296.94, 297.25, 297.75, 298.49, 299.23, 299.84, 300.4, 300.86, 301.45,
  301.82, 302.03, 302.32, 302.68, 302.54, 302.8, 303.75, 304.28, 304.85, 305.03, 305.09, 305.23, 305.28, 305.34,
  305.28, 305.42, 305.63, 305.54, 304.65, 303.59, 302.02, 296.55, 296.79, 301.15, 305.61, 309.95, 313.77,
  324.15, 335.99, 343.75, 293.15, 293.15]],
 'hc': [[253.0, 1468.0, 2748.0, 3320.0, 4155.0, 5180.0, 5943.0, 6410.0, 7204.0, 6089.0, 6766.0, 7926.0, 8435.0,
  8995.0, 9637.0, 10200.0, 10620.0, 10680.0, 10900.0, 11210.0, 11510.0, 11670.0, 11980.0, 11970.0, 12330.0,
  12170.0, 12340.0, 12340.0, 12450.0, 11990.0, 12030.0, 12560.0, 12720.0, 12840.0, 12740.0, 12830.0, 12870.0,
  12800.0, 12890.0, 12810.0, 13060.0, 13190.0, 13700.0, 12710.0, 11830.0, 9665.0, 4005.0, 215.8, 214.8, 213.7,
  212.7, 211.9, 209.6, 207.0, 205.4, 500.0, 500.0], [547.0, 3506.0, 5979.0, 7086.0, 8620.0, 10330.0, 11580.0,
  12340.0, 13530.0, 11680.0, 12640.0, 13830.0, 14240.0, 14880.0, 15740.0, 16510.0, 17060.0, 17070.0, 17330.0,
  17710.0, 18090.0, 18250.0, 18670.0, 18620.0, 19130.0, 18890.0, 19130.0, 19110.0, 19270.0, 18600.0, 18660.0,
  19400.0, 19620.0, 19780.0, 19620.0, 19760.0, 19810.0, 19700.0, 19850.0, 19720.0, 20090.0, 20330.0, 21170.0,
  19910.0, 18770.0, 15680.0, 7595.0, 241.8, 240.6, 239.2, 238.0, 237.0, 234.3, 231.4, 229.6, 500.0, 500.0],
  [595.4, 3778.0, 6375.0, 7536.0, 9124.0, 10870.0, 12140.0, 12910.0, 14180.0, 12050.0, 12900.0, 14200.0,
  14500.0, 15090.0, 15940.0, 16680.0, 17220.0, 17210.0, 17460.0, 17830.0, 18210.0, 18360.0, 18790.0, 18750.0,
  19280.0, 19050.0, 19300.0, 19290.0, 19460.0, 18760.0, 18820.0, 19570.0, 19810.0, 19970.0, 19810.0, 19950.0,
  20000.0, 19890.0, 20050.0, 19910.0, 20290.0, 20590.0, 21560.0, 20390.0, 19300.0, 16130.0, 7743.0, 245.9,
  244.6, 243.3, 242.0, 240.9, 238.0, 234.9, 233.1, 500.0, 500.0], [549.9, 3647.0, 6184.0, 7317.0, 8852.0,
  10530.0, 11730.0, 12460.0, 13720.0, 11510.0, 12220.0, 13580.0, 13830.0, 14410.0, 15260.0, 15940.0, 16450.0,
  16420.0, 16660.0, 17010.0, 17360.0, 17510.0, 17930.0, 17900.0, 18410.0, 18200.0, 18450.0, 18440.0, 18610.0,
  17940.0, 17990.0, 18710.0, 18940.0, 19100.0, 18940.0, 19090.0, 19130.0, 19020.0, 19180.0, 19050.0, 19420.0,
  19730.0, 20760.0, 19700.0, 18700.0, 15650.0, 7338.0, 243.7, 242.4, 241.1, 239.8, 238.7, 235.8, 232.7, 230.8,
  500.0, 500.0], [413.0, 3255.0, 5613.0, 6664.0, 8075.0, 9609.0, 10690.0, 11340.0, 12490.0, 10370.0, 10920.0,
  12190.0, 12450.0, 13090.0, 14000.0, 14610.0, 15070.0, 15040.0, 15250.0, 15570.0, 15900.0, 16040.0, 16430.0,
  16400.0, 16880.0, 16700.0, 16930.0, 16930.0, 17090.0, 16460.0, 16510.0, 17170.0, 17390.0, 17540.0, 17390.0,
  17520.0, 17560.0, 17460.0, 17610.0, 17490.0, 17840.0, 18150.0, 19180.0, 18260.0, 17370.0, 14560.0, 6566.0,
  237.0, 235.8, 234.5, 233.3, 232.2, 229.5, 226.5, 224.8, 500.0, 500.0], [263.4, 2758.0, 4890.0, 5837.0, 7095.0,
  8450.0, 9394.0, 9938.0, 10950.0, 8972.0, 9344.0, 10490.0, 10750.0, 11430.0, 12390.0, 12930.0, 13330.0,
  13300.0, 13490.0, 13770.0, 14070.0, 14200.0, 14560.0, 14540.0, 14990.0, 14830.0, 15050.0, 15050.0, 15200.0,
  14630.0, 14670.0, 15270.0, 15470.0, 15610.0, 15470.0, 15600.0, 15630.0, 15550.0, 15690.0, 15570.0, 15890.0,
  16200.0, 17200.0, 16470.0, 15700.0, 13150.0, 5610.0, 229.0, 227.8, 226.6, 225.5, 224.5, 221.9, 219.2, 217.5,
  500.0, 500.0], [216.9, 1573.0, 3161.0, 3865.0, 4790.0, 5780.0, 6459.0, 6839.0, 7550.0, 6030.0, 6236.0, 7039.0,
  7177.0, 7635.0, 8325.0, 8826.0, 9209.0, 9171.0, 9361.0, 9636.0, 9929.0, 10070.0, 10440.0, 10450.0, 10910.0,
  10790.0, 11020.0, 11030.0, 11190.0, 10640.0, 10680.0, 11280.0, 11500.0, 11630.0, 11530.0, 11630.0, 11650.0,
  11590.0, 11700.0, 11610.0, 11850.0, 12110.0, 12930.0, 12440.0, 11910.0, 9577.0, 3549.0, 216.8, 215.6, 214.5,
  213.4, 212.4, 209.9, 207.2, 205.5, 500.0, 500.0], [210.5, 846.9, 2018.0, 2537.0, 3220.0, 3968.0, 4473.0,
  4743.0, 5252.0, 4037.0, 4136.0, 4679.0, 4721.0, 4999.0, 5452.0, 5880.0, 6202.0, 6140.0, 6287.0, 6498.0,
  6751.0, 6876.0, 7211.0, 7217.0, 7630.0, 7513.0, 7721.0, 7728.0, 7878.0, 7365.0, 7409.0, 7961.0, 8189.0,
  8335.0, 8230.0, 8352.0, 8380.0, 8309.0, 8436.0, 8340.0, 8617.0, 8955.0, 9707.0, 9380.0, 8969.0, 6751.0,
  2071.0, 210.4, 209.2, 208.0, 206.9, 206.0, 203.5, 200.8, 199.1, 500.0, 500.0]],
 'pc': [0.03327, 0.1926, 0.6615, 0.9247, 1.084, 1.27, 1.509, 2.031, 5.551, 5.749, 6.256, 6.669, 6.903, 7.034, 7.239,
  7.352, 7.492, 7.544, 7.558, 7.581, 7.578, 7.584, 7.594, 7.568, 7.59, 7.551, 7.579, 7.573, 7.582, 7.555, 7.552,
  7.63, 7.616, 7.622, 7.631, 7.625, 7.626, 7.6, 7.619, 7.575, 7.212, 6.111, 4.949, 3.826, 2.938, 1.957, 1.304,
  1.024, 0.9136, 0.7525, 0.6259, 0.5622, 0.3959, 0.1725, 0.07381, 0.0, 0.0],
 'k': [[250.0, 11.4], [300.0, 11.43], [350.0, 12.23], [400.0, 13.06], [450.0, 13.91], [500.0, 14.73], [550.0,
  15.53], [600.0, 16.33], [650.0, 17.13], [700.0, 17.9], [750.0, 18.65], [800.0, 19.43], [850.0, 20.23], [900.0,
  21.03], [950.0, 21.83], [1000.0, 22.63], [1050.0, 23.43], [1100.0, 24.23], [1150.0, 25.03], [1200.0, 25.86],
  [1250.0, 26.71], [1300.0, 27.1], [1350.0, 27.1], [1400.0, 27.1], [1450.0, 27.1], [1500.0, 27.1]],
 'cp': [[250.0, 425.0], [300.0, 425.4], [350.0, 436.2], [400.0, 447.0], [450.0, 457.5], [500.0, 468.0], [550.0,
  478.5], [600.0, 489.0], [650.0, 499.5], [700.0, 510.0], [750.0, 520.5], [800.0, 531.0], [850.0, 548.3],
  [900.0, 565.7], [950.0, 583.0], [1000.0, 600.3], [1050.0, 617.7], [1100.0, 635.0], [1150.0, 635.0], [1200.0,
  635.0], [1250.0, 635.0], [1300.0, 635.0], [1350.0, 634.5], [1400.0, 634.0], [1450.0, 634.0], [1500.0, 634.0]],
 'rho': 8170.0,
 'E': [[250.0, 203.61, 0.30197], [350.0, 196.63, 0.28889], [450.0, 191.67, 0.28], [550.0, 186.01, 0.27409], [650.0,
  180.36, 0.27279], [750.0, 174.77, 0.2719], [850.0, 168.08, 0.27452], [950.0, 160.98, 0.28753], [1050.0,
  151.66, 0.31055], [1150.0, 138.28, 0.33131], [1250.0, 120.9, 0.34032], [1350.0, 101.87, 0.39132], [1450.0,
  82.011, 0.45612]],
 'a': [[275.0, 12.8], [325.0, 12.8], [375.0, 12.81], [425.0, 13.15], [475.0, 13.49], [525.0, 13.64], [575.0, 13.79],
  [625.0, 13.94], [675.0, 14.09], [725.0, 14.19], [775.0, 14.3], [825.0, 14.55], [875.0, 14.8], [925.0, 15.15],
  [975.0, 15.5], [1025.0, 15.9], [1075.0, 16.3], [1125.0, 16.75], [1175.0, 17.14], [1225.0, 16.22], [1275.0,
  15.4], [1325.0, 14.65]],
 'tz': 294.261111,
 'pl': [[294.3, 1157.0, 1382.0, 0.206], [699.8, 1027.0, 1193.0, 0.226], [810.9, 1006.0, 1173.0, 0.218], [922.0,
  965.0, 1120.0, 0.251], [1033.0, 723.0, 809.0, 0.121], [1144.0, 236.0, 291.0, 0.68], [1255.0, 66.0, 97.0,
  1.299]],
 'tinit': 293.15,
 'ph': [[2.2, 0.02, 0.05], [3.3, 0.1, 0.5], [2.2, 0.02, 0.05], [300.0, 0.5, 20.0]],
 'ncyc': 3,
}
P = PARAMS
LV = sys.argv[1] if len(sys.argv) > 1 else "m"
HARD = os.environ.get("HARD", "")     # "" linear kinematic to UTS at the tabulated elongation; "epp" perfectly plastic; "k2" twice the slope
Nl, Nch, Nco, Nc, Nr, DX = {"c": (3, 4, 2, 3, 3, 1.0), "m": (5, 6, 3, 5, 4, 0.5), "f": (7, 8, 4, 7, 5, 0.33)}[LV]
M, K1 = Nc + Nr, Nl
K2 = Nl + Nch
K = K2 + Nco
TL, CLO, CW, R = P["t"], P["clo"], P["cw"], P["R"]
CA = math.cos(math.radians(P["alpha"]))
TA = math.tan(math.radians(P["alpha"]))
PHP = math.pi / P["N"]
X0, DXT, RH, HH = P["x0"], P["dxt"], P["rh"], P["hh"]
SUP = 2.25 * R
PI2 = 0.5 * math.pi


def tab(a, x):
    u = min(max((x - X0) / DXT, 0.0), len(a) - 1.000001)
    i = int(u)
    return a[i] + (u - i) * (a[i + 1] - a[i])


TH = [0.0]
for i in range(1, len(RH)):
    TH.append(TH[-1] + TA * DXT / (0.5 * (RH[i] + RH[i - 1]) + TL))
TH0 = tab(TH, 0.0)


def xlat(dx, L=25.0, x1=8.0, g=1.18):
    st = [dx] * int(round(x1 / dx))
    s, d, o = x1, dx, []
    while s < L - 1e-9:
        d *= g
        o.append(d)
        s += d
    st += [v * (L - x1) / sum(o) for v in o]
    p = [0.0]
    for v in st:
        p.append(p[-1] + v)
    return [-v for v in p[:0:-1]] + p


XL = xlat(DX)
NI = len(XL) - 1


def xi(a):
    return XL[a // 2] if a % 2 == 0 else 0.5 * (XL[a // 2] + XL[a // 2 + 1])


def zlev(h):
    z = [TL * (0.5 * m / Nl + 0.25 * (1 - math.cos(math.pi * m / Nl))) for m in range(Nl + 1)]
    z += [TL + h * 0.5 * (1 - math.cos(math.pi * m / Nch)) for m in range(1, Nch + 1)]
    return z + [TL + h + CLO * m / Nco for m in range(1, Nco + 1)]


def cp1(m, cmax):
    if m <= Nc:
        return CW * math.sin(PI2 * m / Nc)
    return CW + (cmax - CW) * (1 - math.cos(PI2 * (m - Nc) / Nr))


def corner(rr, up):
    v = math.sqrt(rr * rr - CW * CW)
    e1 = (-CA, CW / v)
    n = math.hypot(*e1)
    e1 = (e1[0] / n, e1[1] / n)
    e2 = (0.0, 1.0 if up else -1.0)
    O = (CW * CA, v)
    g = math.acos(e1[0] * e2[0] + e1[1] * e2[1])
    d = R / math.tan(0.5 * g)
    b = (e1[0] + e2[0], e1[1] + e2[1])
    s = R / math.sin(0.5 * g) / math.hypot(*b)
    C = (O[0] + s * b[0], O[1] + s * b[1])
    a = ((O[0] + d * e1[0] - C[0]) / R, (O[1] + d * e1[1] - C[1]) / R)
    c = ((O[0] + d * e2[0] - C[0]) / R, (O[1] + d * e2[1] - C[1]) / R)
    return O, e1, e2, d, C, a, c, math.acos(max(-1.0, min(1.0, a[0] * c[0] + a[1] * c[1])))


def fil(q, co):
    O, e1, e2, d, C, a, c, om = co
    best = None
    for k, e in ((0, e1), (1, e2)):
        t = max((q[0] - O[0]) * e[0] + (q[1] - O[1]) * e[1], 0.0)
        pt = (O[0] + t * e[0], O[1] + t * e[1])
        dist = math.hypot(q[0] - pt[0], q[1] - pt[1])
        if best is None or dist < best[0] - 1e-15:
            best = (dist, t, k, pt)
    dist, t, k, pt = best
    if dist >= SUP or t >= d:
        return 0.0, 0.0
    f = (d - t if k == 0 else d + t) / (2 * d)
    w1, w2 = math.sin((1 - f) * om) / math.sin(om), math.sin(f * om) / math.sin(om)
    r = dist / SUP
    psi = 1 - 3 * r * r + 2 * r ** 3
    return (C[0] + R * (w1 * a[0] + w2 * c[0]) - pt[0]) * psi, (C[1] + R * (w1 * a[1] + w2 * c[1]) - pt[1]) * psi


_cc, _nd, NID, NODES = {}, {}, {}, []


def node(a, b, c):
    x = xi(a)
    rh, h = tab(RH, x), tab(HH, x)
    z = zlev(h)
    rho = rh + (z[c // 2] if c % 2 == 0 else 0.5 * (z[c // 2] + z[c // 2 + 1]))
    cmax = rho * math.sin(PHP)
    m2 = abs(b)
    cc = cp1(m2 // 2, cmax) if m2 % 2 == 0 else 0.5 * (cp1(m2 // 2, cmax) + cp1(m2 // 2 + 1, cmax))
    q = (cc * CA, math.sqrt(rho * rho - cc * cc))
    if a not in _cc:
        _cc[a] = (corner(rh + TL, True), corner(rh + TL + h, False))
    dx = dy = 0.0
    for co in _cc[a]:
        u, v = fil(q, co)
        dx += u
        dy += v
    c2, v2 = (q[0] + dx) / CA, q[1] + dy
    r2 = math.hypot(c2, v2)
    th = math.atan2(c2, v2) * (1.0 if b >= 0 else -1.0) + tab(TH, x) - TH0
    return (x, r2 * math.cos(th), r2 * math.sin(th))


def nid(a, b, c):
    key = (a, b, c)
    if key not in NID:
        NID[key] = len(NODES) + 1
        NODES.append(node(a, b, c))
    return NID[key]


def void(j, k):
    return K1 <= k < K2 and -Nc <= j < Nc


ELEM, EKEY = [], []
for i in range(NI):
    for k in range(K):
        for j in range(-M, M):
            if void(j, k):
                continue
            a, b, c = 2 * i, 2 * j, 2 * k
            ks = [(a, b, c), (a, b, c + 2), (a, b + 2, c + 2), (a, b + 2, c), (a + 2, b, c), (a + 2, b, c + 2),
                  (a + 2, b + 2, c + 2), (a + 2, b + 2, c), (a, b, c + 1), (a, b + 1, c + 2), (a, b + 2, c + 1),
                  (a, b + 1, c), (a + 2, b, c + 1), (a + 2, b + 1, c + 2), (a + 2, b + 2, c + 1), (a + 2, b + 1, c),
                  (a + 1, b, c), (a + 1, b, c + 2), (a + 1, b + 2, c + 2), (a + 1, b + 2, c)]
            ELEM.append([nid(*q) for q in ks])
            EKEY.append((i, j, k))
NN, NE = len(NODES), len(ELEM)
ZE = P["zed"]
Z = len(ZE) - 1


def zone_of(x):
    for z in range(Z - 1):
        if x < ZE[z + 1]:
            return z
    return Z - 1


def near(x):
    return min(range(NI + 1), key=lambda i: abs(XL[i] - x))


PROBES = {}
for xp in (-3.0, -1.0, 0.0):
    i = near(xp)
    for nm, (j, k) in (("hc", (0, 0)), ("hw", (Nc, 0)), ("hr", (M, 0)), ("cc", (0, K1)), ("cw", (Nc, K1)), ("oc", (0, K))):
        PROBES["%s_x%g" % (nm, XL[i])] = NID[(2 * i, 2 * j, 2 * k)]
HS = [i for i in range(NI + 1) if -4.0 <= XL[i] <= 5.0]      # hot face along the rib-centre line: where the plastic strain peaks
for i in HS:
    PROBES["hs_x%g" % XL[i]] = NID[(2 * i, 2 * M, 0)]
PX = [near(x) for x in (-3.0, -1.0, 0.0)]
PJ = (-M, -Nc - 1, -1, 0, Nc - 1, Nc, M - 1)


def w_mesh():
    with open("sec_nodes.inp", "w") as f:
        for n, p in enumerate(NODES):
            f.write("%d, %.9e, %.9e, %.9e\n" % (n + 1, p[0] * 1e-3, p[1] * 1e-3, p[2] * 1e-3))
    with open("sec_elem.inp", "w") as f:
        for e, c in enumerate(ELEM):
            f.write("%d, " % (e + 1) + ", ".join(map(str, c[:15])) + ",\n" + ", ".join(map(str, c[15:])) + "\n")
    hot, cz, probe = {}, {}, []
    for e, (i, j, k) in enumerate(EKEY):
        en, z = e + 1, zone_of(0.5 * (XL[i] + XL[i + 1]))
        if k == 0:
            hot.setdefault(i, []).append(en)
        if k == K1 - 1 and -Nc <= j < Nc:
            cz.setdefault((z, 4), []).append(en)
        if k == K2 and -Nc <= j < Nc:
            cz.setdefault((z, 6), []).append(en)
        if K1 <= k < K2 and j == -Nc - 1:
            cz.setdefault((z, 5), []).append(en)
        if K1 <= k < K2 and j == Nc:
            cz.setdefault((z, 3), []).append(en)
        if k < K1 and i in PX and j in PJ:
            probe.append(en)
        elif k == 0 and j == M - 1 and (i in HS or i + 1 in HS):
            probe.append(en)
    with open("sec_sets.inp", "w") as f:
        def es(name, ids):
            f.write("*Elset, elset=%s\n" % name)
            for q in range(0, len(ids), 12):
                f.write(", ".join(map(str, ids[q:q + 12])) + "\n")
        for i, ids in sorted(hot.items()):
            es("HOT%d_S6" % i, ids)
            f.write("*Surface, type=ELEMENT, name=HOT%d\nHOT%d_S6, S6\n" % (i, i))
        for z in range(Z):
            for fc in (3, 4, 5, 6):
                if (z, fc) in cz:
                    es("CZ%d_S%d" % (z, fc), cz[(z, fc)])
            f.write("*Surface, type=ELEMENT, name=CZ%d\n" % z)
            for fc in (3, 4, 5, 6):
                if (z, fc) in cz:
                    f.write("CZ%d_S%d, S%d\n" % (z, fc, fc))
        es("PROBE", probe)
        f.write("*Nset, nset=ALLN, generate\n1, %d, 1\n*Nset, nset=PROBEN\n" % NN)
        pn = sorted(set(PROBES.values()))
        for q in range(0, len(pn), 12):
            f.write(", ".join(map(str, pn[q:q + 12])) + "\n")
    return sorted(hot)


def w_cyc():
    ends, pairs = [[], []], []
    for (a, b, c), n in NID.items():
        if a == 0:
            ends[0].append(n)
        if a == 2 * NI:
            ends[1].append(n)
        if b == -2 * M:
            pairs.append((n, NID[(a, 2 * M, c)], a in (0, 2 * NI)))
    h0 = NID[(NI, 0, 0)]
    with open("sec_cyc.inp", "w") as f:
        f.write("*Transform, nset=ALLN, type=C\n0., 0., 0., 1., 0., 0.\n*Equation\n")
        for p, q, e in pairs:
            for d in (1, 2) if e else (1, 2, 3):
                f.write("2\n%d, %d, 1., %d, %d, -1.\n" % (p, d, q, d))
        for e in ends:
            for n in e[1:]:
                f.write("2\n%d, 3, 1., %d, 3, -1.\n" % (n, e[0]))
        f.write("*Nset, nset=FIXX\n%d\n*Nset, nset=FIXT\n%d\n" % (ends[0][0], h0))


def mat(f, ep):
    f.write("*Material, name=IN718\n*Conductivity\n")
    for T, v in P["k"]:
        f.write("%.5g, %.1f\n" % (v, T))
    f.write("*Density\n%g\n*Specific Heat\n" % P["rho"])
    for T, v in P["cp"]:
        f.write("%.5g, %.1f\n" % (v, T))
    f.write("*Elastic\n")
    for T, e, nu in P["E"]:
        f.write("%.6e, %.4f, %.1f\n" % (e * 1e9, nu, T))
    f.write("*Expansion, zero=%.2f\n" % P["tz"])
    for T, a in P["a"]:
        f.write("%.5e, %.1f\n" % (a * 1e-6, T))
    if ep:
        f.write("*Plastic, hardening=KINEMATIC\n")
        for T, sy, su, epu in P["pl"]:
            if HARD == "epp":
                f.write("%.6e, 0., %.1f\n" % (sy * 1e6, T))
            else:
                f.write("%.6e, 0., %.1f\n%.6e, %.4f, %.1f\n" % (sy * 1e6, T, su * 1e6, epu / (2.0 if HARD == "k2" else 1.0), T))


def amp(f, name, vals, nc=1, sc=1.0):
    f.write("*Amplitude, name=%s, time=TOTAL TIME\n" % name)
    T = P["tt"][-1]
    row = []
    for c in range(nc):
        for t, v in zip(P["tt"], vals):
            row.append("%.4f, %.6g" % (t + c * T + 1e-4 * c, v * sc))
            if len(row) == 4:
                f.write(", ".join(row) + "\n")
                row = []
    if row:
        f.write(", ".join(row) + "\n")


def head(f, tag, et):
    f.write("*Heading\nTC-A sector 3-D %s mesh %s\n*Node\n*Include, input=sec_nodes.inp\n" % (tag, LV))
    f.write("*Element, type=%s, elset=ALL\n*Include, input=sec_elem.inp\n*Include, input=sec_sets.inp\n" % et)


def hotlines(f, hot, fn, key="hg"):
    for i in hot:
        f.write("HOT%d, %s\n" % (i, fn(tab(P[key], 0.5 * (XL[i] + XL[i + 1])))))


def w_heat(tag, tr, hot):
    with open("sec_%s.inp" % tag, "w") as f:
        head(f, tag, "DC3D20")
        f.write("*Solid Section, elset=ALL, material=IN718\n")
        mat(f, False)
        if not tr:
            f.write("*Step, name=HEAT\n*Heat Transfer, steady state\n1., 1., 1e-05, 1.\n*Sfilm\n")
            hotlines(f, hot, lambda h: "F, %.4f, %.5e" % (P["T0"], h))
            for z in range(Z):
                f.write("CZ%d, F, %.4f, %.5e\n" % (z, P["ss"][z][1], P["ss"][z][0]))
            f.write("*Output, field\n*Node Output\nNT\n*End Step\n")
            return
        amp(f, "AFH", P["fh"])
        amp(f, "AT0", P["ft0"])
        for z in range(Z):
            amp(f, "ATB%d" % z, P["tb"][z])
            amp(f, "AHC%d" % z, P["hc"][z])
        f.write("*Initial Conditions, type=TEMPERATURE\nALLN, %.2f\n" % P["tinit"])
        for n, (dt, i0, mx) in zip(("P1", "P2", "P3", "P4"), P["ph"]):
            f.write("*Step, name=%s, inc=5000\n*Heat Transfer, end=PERIOD, deltmx=40.\n%g, %g, 1e-5, %g\n" % (n, i0, dt, mx))
            f.write("*Sfilm, film amplitude=AFH, amplitude=AT0\n")
            hotlines(f, hot, lambda h: "F, 1., %.5e" % h)
            for z in range(Z):
                f.write("*Sfilm, film amplitude=AHC%d, amplitude=ATB%d\nCZ%d, F, 1., 1.\n" % (z, z, z))
            f.write("*Output, field, number interval=4\n*Node Output\nNT\n*End Step\n")


def w_stress(tag, heat, tr, ep, nc, hot):
    pf = lambda v: "P, %.6e" % (v * 1e6)                      # noqa: E731
    with open("sec_%s.inp" % tag, "w") as f:
        head(f, tag, "C3D20R")
        f.write("*Include, input=sec_cyc.inp\n*Orientation, name=CYL, system=CYLINDRICAL\n0., 0., 0., 1., 0., 0.\n")
        f.write("*Solid Section, elset=ALL, material=IN718, orientation=CYL\n")
        mat(f, ep)
        f.write("*Initial Conditions, type=TEMPERATURE\nALLN, %.2f\n*Boundary\nFIXX, 3, 3\nFIXT, 2, 2\n" % P["tinit"])
        if not tr:
            f.write("*Step, name=LOAD\n*Static\n0.1, 1., 1e-05, 1.\n*Temperature, file=%s, bstep=1, binc=1\n*Dsload\n" % heat)
            hotlines(f, hot, pf, "pg")
            for z in range(Z):
                f.write("CZ%d, P, %.6e\n" % (z, P["ss"][z][2] * 1e6))
            f.write("*Output, field\n*Node Output\nU, NT\n*Element Output, position=NODES\nS, MISES%s\n*End Step\n" % (", PEEQ" if ep else ""))
            return
        amp(f, "APG", P["pn"], nc)
        amp(f, "APC", P["pc"], nc, 1e6)
        for c in range(nc):
            for n, (dt, i0, mx) in zip(("P1", "P2", "P3", "P4"), P["ph"]):
                f.write("*Step, name=C%d%s, inc=5000\n*Static\n%g, %g, 1e-6, %g\n" % (c + 1, n, i0, dt, mx))
                f.write("*Temperature, file=%s, bstep=%s, estep=%s\n" % (heat, n[1], n[1]))
                if c == 0 and n == "P1":
                    f.write("*Dsload, amplitude=APG\n")
                    hotlines(f, hot, pf, "pg")
                    f.write("*Dsload, amplitude=APC\n")
                    for z in range(Z):
                        f.write("CZ%d, P, 1.\n" % z)
                f.write("*Output, field, name=FP, frequency=1\n*Element Output, elset=PROBE\nS, PE, PEEQ\n*Node Output, nset=PROBEN\nNT\n")
                f.write("*Output, field, name=FA, number interval=2\n*Node Output\nU, NT\n*Element Output, position=NODES\nS, MISES, PEEQ\n*End Step\n")


LMAX = 12.0


def w_collapse(tag, heat, hot):
    """steady hot temperature field fixed; pressure difference (coolant minus gas, per zone mean) ramped from 1x to LMAX x"""
    pf = lambda v: "P, %.6e" % (v * 1e6)                      # noqa: E731
    zg = []
    for z in range(Z):
        xs = [ZE[z] + (ZE[z + 1] - ZE[z]) * u / 20.0 for u in range(21)]
        zg.append(sum(tab(P["pg"], x) for x in xs) / 21.0)
    with open("sec_%s.inp" % tag, "w") as f:
        head(f, tag, "C3D20R")
        f.write("*Include, input=sec_cyc.inp\n*Orientation, name=CYL, system=CYLINDRICAL\n0., 0., 0., 1., 0., 0.\n")
        f.write("*Solid Section, elset=ALL, material=IN718, orientation=CYL\n")
        mat(f, True)
        f.write("*Initial Conditions, type=TEMPERATURE\nALLN, %.2f\n*Boundary\nFIXX, 3, 3\nFIXT, 2, 2\n" % P["tinit"])
        f.write("*Step, name=LOAD, nlgeom=YES, inc=200\n*Static\n0.1, 1., 1e-05, 1.\n*Temperature, file=%s, bstep=1, binc=1\n*Dsload\n" % heat)
        hotlines(f, hot, pf, "pg")
        for z in range(Z):
            f.write("CZ%d, P, %.6e\n" % (z, P["ss"][z][2] * 1e6))
        f.write("*Output, field\n*Node Output\nU, NT\n*Element Output, position=NODES\nS, MISES, PEEQ\n*End Step\n")
        f.write("*Step, name=COLL, nlgeom=YES, inc=2000\n*Static\n0.01, 1., 1e-07, 0.02\n*Dsload\n")
        for z in range(Z):
            pc = P["ss"][z][2]
            f.write("CZ%d, P, %.6e\n" % (z, (zg[z] + LMAX * (pc - zg[z])) * 1e6))
        f.write("*Output, field, number interval=60\n*Node Output\nU\n*Element Output, position=NODES\nMISES, PEEQ\n*End Step\n")


EXT_COLL = """import math
from odbAccess import openOdb
PR = %r
LMAX = %r
o = openOdb("sec_stress_coll.odb", readOnly=True)
rows = []
for sn in ("LOAD", "COLL"):
    for fr in o.steps[sn].frames:
        lam = 1.0 if sn == "LOAD" else 1.0 + (LMAX - 1.0) * fr.frameValue
        U = dict((v.nodeLabel, v.data) for v in fr.fieldOutputs["U"].values)
        PE = max(v.data for v in fr.fieldOutputs["PEEQ"].values)
        um = max(math.sqrt(sum(c * c for c in v.data)) for v in fr.fieldOutputs["U"].values)
        rows.append([sn, lam, PE, um * 1e3] + [math.sqrt(sum(c * c for c in U[PR[nm]])) * 1e3 for nm in sorted(PR)])
with open("coll_results.csv", "w") as f:
    f.write("step,lambda,PEEQ_max,Umax_um," + ",".join("U_" + nm for nm in sorted(PR)) + "\\n")
    for r in rows:
        f.write(",".join(str(x) if not isinstance(x, float) else "%%.5g" %% x for x in r) + "\\n")
print(open("coll_results.csv").read())
"""


EXT_SS = """from odbAccess import openOdb
from abaqusConstants import ELEMENT_NODAL
PR = %r
rows = []
ho = openOdb("sec_heat_ss.odb", readOnly=True)
T = dict((v.nodeLabel, v.data) for v in ho.steps["HEAT"].frames[-1].fieldOutputs["NT11"].values)
for case in ("el", "ep"):
    o = openOdb("sec_stress_ss_" + case + ".odb", readOnly=True)
    fr = o.steps["LOAD"].frames[-1]
    S = fr.fieldOutputs["S"].getSubset(position=ELEMENT_NODAL)
    PE = fr.fieldOutputs["PEEQ"].getSubset(position=ELEMENT_NODAL) if case == "ep" else None
    acc = {}
    for v in S.values:
        acc.setdefault(v.nodeLabel, []).append(v)
    pe = {}
    if PE:
        for v in PE.values:
            pe.setdefault(v.nodeLabel, []).append(v.data)
    for nm in sorted(PR):
        d = acc[PR[nm]]
        k = float(len(d))
        s = [sum(v.data[i] for v in d) / k / 1e6 for i in range(6)]
        mi = sum(v.mises for v in d) / k / 1e6
        q = sum(pe[PR[nm]]) / len(pe[PR[nm]]) if PE else 0.0
        rows.append([case, nm, PR[nm], T[PR[nm]]] + s + [mi, q])
    o.close()
with open("ss_results.csv", "w") as f:
    f.write("case,probe,node,T_K,S11_rad,S22_hoop,S33_ax,S12,S13,S23,Mises_MPa,PEEQ\\n")
    for r in rows:
        f.write(",".join(str(x) if not isinstance(x, float) else "%%.5g" %% x for x in r) + "\\n")
print(open("ss_results.csv").read())
"""

EXT_TR = """import math
from odbAccess import openOdb
from abaqusConstants import ELEMENT_NODAL
PR = %r
o = openOdb("sec_stress_tr.odb", readOnly=True)
es = o.rootAssembly.instances["PART-1-1"].elementSets["PROBE"]
ns = o.rootAssembly.instances["PART-1-1"].nodeSets["PROBEN"]
H = {}
tb = 0.0
for st in o.steps.values():
    cyc, ph = int(st.name[1]), st.name[2:]
    for fr in st.frames:
        fo = fr.fieldOutputs
        if "PEEQ" not in fo.keys() or "S" not in fo.keys():
            continue
        acc = {}
        for nm in ("S", "PE", "PEEQ"):
            for v in fo[nm].getSubset(region=es, position=ELEMENT_NODAL).values:
                acc.setdefault(v.nodeLabel, {}).setdefault(nm, []).append(v.data)
        Tn = dict((v.nodeLabel, v.data) for v in fo["NT11"].getSubset(region=ns).values) if "NT11" in fo.keys() else {}
        for nm, n in PR.items():
            if n not in acc or "S" not in acc[n] or "PE" not in acc[n]:
                continue
            a = acc[n]
            k = float(len(a["S"][0]) and len(a["S"]))
            av = lambda L: [sum(x[i] for x in L) / len(L) for i in range(len(L[0]))]
            q = av([[x] for x in a["PEEQ"]]) if False else sum(a["PEEQ"]) / len(a["PEEQ"])
            H.setdefault(nm, []).append((cyc, ph, tb + fr.frameValue, Tn.get(n, 0.0), [x / 1e6 for x in av(a["S"])], av(a["PE"]), q))
    tb += st.timePeriod
def eq(a, b):
    d = [a[i] - b[i] for i in range(6)]
    return math.sqrt(2.0 / 3.0 * (d[0] ** 2 + d[1] ** 2 + d[2] ** 2 + 0.5 * (d[3] ** 2 + d[4] ** 2 + d[5] ** 2)))   # ODB PE shear components are engineering shear (checked against PEEQ increments)
rows = []
for nm in sorted(H):
    L = H[nm]
    for c in sorted(set(r[0] for r in L)):
        C = [r for r in L if r[0] == c]
        rng = max(eq(a[5], b[5]) for a in C[::2] for b in C[::2])
        e = C[-1]
        rows.append([c, nm, max(r[3] for r in C), min(r[4][1] for r in C), max(r[4][1] for r in C), rng, e[6], e[5][1], e[5][2], e[4][0], e[4][1], e[4][2]])
with open("tr_summary.csv", "w") as f:
    f.write("cycle,probe,Tmax,S22min,S22max,dEps_p_eq,PEEQ_end,PE22_end,PE33_end,S11_end,S22_end,S33_end\\n")
    for r in rows:
        f.write(",".join(str(x) if not isinstance(x, float) else "%%.5g" %% x for x in r) + "\\n")
with open("tr_history.csv", "w") as f:
    f.write("probe,cycle,phase,t,T,S11,S22,S33,PE11,PE22,PE33,PEEQ\\n")
    for nm in sorted(H):
        for r in H[nm]:
            f.write("%%s,%%d,%%s,%%.4f,%%.2f,%%.4g,%%.4g,%%.4g,%%.5g,%%.5g,%%.5g,%%.5g\\n" %% ((nm, r[0], r[1], r[2], r[3]) + tuple(r[4][:3]) + tuple(r[5][:3]) + (r[6],)))
print(open("tr_summary.csv").read())
"""


if __name__ == "__main__":
    hot = w_mesh()
    w_cyc()
    w_heat("heat_ss", False, hot)
    w_heat("heat_tr", True, hot)
    w_stress("stress_ss_el", "sec_heat_ss", False, False, 1, hot)
    w_stress("stress_ss_ep", "sec_heat_ss", False, True, 1, hot)
    w_stress("stress_tr", "sec_heat_tr", True, True, P["ncyc"], hot)
    w_collapse("stress_coll", "sec_heat_ss", hot)
    open("ext_coll.py", "w").write(EXT_COLL % ({k: v for k, v in PROBES.items() if k.split("_")[0] in ("hc", "hr", "cc")}, LMAX))
    open("ext_ss.py", "w").write(EXT_SS % PROBES)
    open("ext_tr.py", "w").write(EXT_TR % dict((k, v) for k, v in PROBES.items() if not k.startswith("oc")))
    print("mesh", LV, "nodes", NN, "elements", NE, "slices", NI, "probes", len(PROBES))
