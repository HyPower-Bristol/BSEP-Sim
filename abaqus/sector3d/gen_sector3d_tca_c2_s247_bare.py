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
  8.22926, 8.21784, 8.21402, 8.22418, 8.25468, 8.30567, 8.37743, 8.47032, 8.58484, 8.7216, 8.8814, 9.06519,
  9.27416, 9.50561, 9.73851, 9.9696, 10.1989, 10.4265, 10.6522, 10.8762, 11.0985, 11.319, 11.5378, 11.7549,
  11.9702, 12.1839, 12.3958, 12.606, 12.8145, 13.0214, 13.2266, 13.4301, 13.6319, 13.8321, 14.0307, 14.2276,
  14.4229, 14.6165, 14.8085, 14.9989, 15.1878, 15.375, 15.5606, 15.7446, 15.9271, 16.108, 16.2873, 16.465,
  16.6413, 16.8159, 16.989, 17.1606, 17.3307],
 'hh': [3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 2.9729, 2.8968, 2.8208, 2.7447, 2.6686, 2.5925, 2.5164, 2.4403, 2.3642, 2.2881,
  2.212, 2.1359, 2.0599, 1.9838, 1.9077, 1.8316, 1.7555, 1.6794, 1.6033, 1.5272, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5,
  1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5,
  1.5, 1.5, 1.5, 1.5326, 1.6087, 1.6848, 1.7609, 1.837, 1.9131, 1.9892, 2.0653, 2.1413, 2.2174, 2.2935, 2.3696,
  2.4457, 2.5218, 2.5979, 2.674, 2.7501, 2.8261, 2.9022, 2.9783, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0,
  3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0],
 'hg': [1568.0, 1610.0, 1658.0, 1709.0, 1762.0, 1817.0, 1875.0, 1935.0, 1999.0, 2066.0, 2137.0, 2212.0, 2292.0,
  2376.0, 2464.0, 2558.0, 2658.0, 2764.0, 2875.0, 2988.0, 3104.0, 3221.0, 3341.0, 3462.0, 3584.0, 3708.0,
  3829.0, 3949.0, 4069.0, 4188.0, 4306.0, 4423.0, 4537.0, 4648.0, 4756.0, 4861.0, 4962.0, 5057.0, 5148.0,
  5233.0, 5311.0, 5383.0, 5447.0, 5504.0, 5553.0, 5593.0, 5625.0, 5649.0, 5663.0, 5668.0, 5663.0, 5639.0,
  5589.0, 5515.0, 5416.0, 5299.0, 5161.0, 5005.0, 4832.0, 4645.0, 4447.0, 4243.0, 4052.0, 3876.0, 3713.0,
  3563.0, 3422.0, 3291.0, 3169.0, 3054.0, 2947.0, 2846.0, 2751.0, 2662.0, 2578.0, 2499.0, 2424.0, 2354.0,
  2288.0, 2225.0, 2165.0, 2109.0, 2055.0, 2004.0, 1955.0, 1908.0, 1864.0, 1821.0, 1781.0, 1741.0, 1704.0,
  1668.0, 1634.0, 1601.0, 1569.0, 1538.0, 1508.0, 1478.0, 1450.0, 1422.0, 1396.0],
 'pg': [5.8397, 5.8358, 5.8313, 5.8263, 5.8209, 5.815, 5.8085, 5.8014, 5.7935, 5.7848, 5.7752, 5.7646, 5.7528,
  5.7396, 5.7249, 5.7084, 5.6899, 5.669, 5.6457, 5.6204, 5.5929, 5.5631, 5.5309, 5.4961, 5.4586, 5.4183, 5.375,
  5.3285, 5.2789, 5.2259, 5.1694, 5.1094, 5.0458, 4.9785, 4.9075, 4.8327, 4.7542, 4.672, 4.5861, 4.4965, 4.4035,
  4.3072, 4.2076, 4.105, 3.9996, 3.8917, 3.7814, 3.6691, 3.5551, 3.4397, 3.323, 3.1312, 2.9387, 2.7469, 2.557,
  2.3704, 2.188, 2.0109, 1.84, 1.6761, 1.5196, 1.3735, 1.2482, 1.1407, 1.0472, 0.96506, 0.8924, 0.82766,
  0.76964, 0.71737, 0.67008, 0.62712, 0.58795, 0.55212, 0.51924, 0.48899, 0.46109, 0.43529, 0.41138, 0.38918,
  0.36852, 0.34926, 0.33128, 0.31445, 0.29869, 0.28391, 0.27002, 0.25695, 0.24464, 0.23302, 0.22206, 0.21169,
  0.20189, 0.19259, 0.18378, 0.17542, 0.16747, 0.15991, 0.15272, 0.14587, 0.13934],
 'T0': 2772.71138,
 'zed': [-25.0, -14.0, -7.0, -3.0, 0.0, 3.0, 7.0, 14.0, 25.0],
 'ss': [[13431.3, 325.384, 7.29754], [20290.6, 320.766, 7.33561], [19925.1, 317.733, 7.4663], [19445.8, 315.782,
  7.55176], [18935.1, 314.106, 7.62612], [16108.0, 312.133, 7.73915], [11168.2, 309.242, 7.85612], [8681.57,
  305.219, 7.91504]],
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
 'tb': [[293.15, 293.15, 293.15, 293.18, 293.56, 294.22, 294.96, 295.71, 296.64, 298.67, 301.47, 304.27, 306.85,
  309.15, 311.1, 312.73, 314.04, 315.32, 316.44, 318.18, 319.47, 320.54, 321.19, 321.8, 322.21, 322.51, 322.55,
  322.9, 323.13, 323.4, 323.76, 324.82, 325.11, 325.67, 326.02, 325.82, 326.03, 326.21, 325.97, 326.04, 325.88,
  324.84, 321.6, 317.7, 314.46, 311.91, 305.85, 299.12, 302.69, 306.33, 309.93, 313.38, 322.76, 333.42, 340.31,
  293.15, 293.15], [293.15, 293.15, 293.15, 293.18, 293.56, 294.17, 294.82, 295.5, 296.35, 298.23, 300.71,
  303.1, 305.3, 307.25, 308.91, 310.27, 311.35, 312.37, 313.33, 314.75, 315.83, 316.7, 317.24, 317.75, 318.14,
  318.43, 318.44, 318.77, 319.02, 319.18, 319.55, 320.54, 320.86, 321.44, 321.78, 321.6, 321.79, 321.94, 321.75,
  321.8, 321.67, 320.84, 318.02, 314.65, 311.8, 309.48, 303.46, 297.56, 301.47, 305.66, 309.68, 313.41, 323.37,
  334.31, 341.19, 293.15, 293.15], [293.15, 293.15, 293.15, 293.18, 293.5, 294.0, 294.55, 295.12, 295.84,
  297.39, 299.42, 301.47, 303.3, 304.99, 306.45, 307.66, 308.63, 309.51, 310.4, 311.71, 312.74, 313.58, 314.14,
  314.65, 315.09, 315.41, 315.46, 315.79, 316.06, 316.16, 316.52, 317.5, 317.87, 318.45, 318.76, 318.62, 318.81,
  318.94, 318.79, 318.82, 318.74, 318.1, 315.8, 312.89, 310.38, 308.19, 302.13, 297.28, 301.39, 305.73, 309.82,
  313.77, 324.25, 335.69, 342.82, 293.15, 293.15], [293.15, 293.15, 293.15, 293.18, 293.44, 293.86, 294.33,
  294.83, 295.45, 296.74, 298.42, 300.22, 301.81, 303.31, 304.65, 305.77, 306.68, 307.49, 308.34, 309.6, 310.62,
  311.45, 312.04, 312.57, 313.06, 313.41, 313.49, 313.82, 314.12, 314.17, 314.52, 315.5, 315.9, 316.49, 316.78,
  316.67, 316.84, 316.96, 316.85, 316.87, 316.81, 316.32, 314.4, 311.82, 309.55, 307.44, 301.35, 297.19, 301.38,
  305.75, 309.84, 313.89, 324.63, 336.4, 343.71, 293.15, 293.15], [293.15, 293.15, 293.15, 293.17, 293.38,
  293.72, 294.11, 294.53, 295.05, 296.1, 297.47, 299.03, 300.41, 301.76, 303.0, 304.05, 304.92, 305.67, 306.49,
  307.73, 308.75, 309.59, 310.2, 310.75, 311.29, 311.66, 311.77, 312.1, 312.42, 312.44, 312.77, 313.75, 314.18,
  314.77, 315.04, 314.96, 315.12, 315.24, 315.15, 315.16, 315.13, 314.78, 313.2, 310.94, 308.86, 306.84, 300.74,
  297.13, 301.29, 305.6, 309.68, 313.61, 324.11, 335.69, 342.96, 293.15, 293.15], [293.15, 293.15, 293.15,
  293.16, 293.31, 293.56, 293.86, 294.18, 294.59, 295.35, 296.35, 297.63, 298.76, 299.94, 301.06, 302.03,
  302.87, 303.54, 304.34, 305.54, 306.56, 307.4, 308.05, 308.62, 309.21, 309.61, 309.76, 310.09, 310.43, 310.41,
  310.73, 311.71, 312.18, 312.77, 313.01, 312.96, 313.12, 313.22, 313.17, 313.16, 313.17, 312.98, 311.8, 309.92,
  308.06, 306.14, 300.02, 297.08, 301.17, 305.41, 309.46, 313.24, 323.38, 334.68, 341.86, 293.15, 293.15],
  [293.15, 293.15, 293.15, 293.16, 293.23, 293.39, 293.58, 293.8, 294.07, 294.52, 295.12, 296.03, 296.82, 297.7,
  298.58, 299.4, 300.13, 300.68, 301.38, 302.46, 303.43, 304.24, 304.91, 305.48, 306.13, 306.56, 306.75, 307.09,
  307.45, 307.37, 307.68, 308.67, 309.19, 309.77, 309.99, 309.99, 310.13, 310.21, 310.21, 310.18, 310.24,
  310.24, 309.56, 308.15, 306.63, 304.84, 298.8, 297.01, 301.23, 305.46, 309.54, 313.36, 323.71, 335.44, 343.04,
  293.15, 293.15], [293.15, 293.15, 293.15, 293.15, 293.18, 293.25, 293.35, 293.47, 293.62, 293.8, 294.06,
  294.59, 295.02, 295.55, 296.11, 296.68, 297.21, 297.55, 298.07, 298.86, 299.63, 300.27, 300.86, 301.33,
  301.94, 302.32, 302.54, 302.83, 303.19, 303.05, 303.33, 304.27, 304.81, 305.38, 305.57, 305.63, 305.76,
  305.81, 305.87, 305.82, 305.95, 306.14, 306.0, 305.06, 303.96, 302.36, 296.76, 296.83, 301.19, 305.62, 309.95,
  313.77, 324.17, 336.04, 343.82, 293.15, 293.15]],
 'hc': [[240.0, 1414.0, 2607.0, 3140.0, 3932.0, 4930.0, 5676.0, 6132.0, 6916.0, 5843.0, 6518.0, 7704.0, 8168.0,
  8676.0, 9320.0, 9894.0, 10330.0, 10400.0, 10610.0, 10940.0, 11240.0, 11410.0, 11720.0, 11710.0, 12070.0,
  11910.0, 12080.0, 12080.0, 12180.0, 11730.0, 11770.0, 12300.0, 12460.0, 12580.0, 12470.0, 12560.0, 12600.0,
  12530.0, 12630.0, 12540.0, 12790.0, 12920.0, 13400.0, 12380.0, 11490.0, 9326.0, 3837.0, 215.0, 214.0, 213.0,
  212.0, 211.1, 208.8, 206.3, 204.7, 500.0, 500.0], [524.3, 3412.0, 5843.0, 6931.0, 8442.0, 10130.0, 11370.0,
  12120.0, 13300.0, 11510.0, 12470.0, 13680.0, 14100.0, 14730.0, 15600.0, 16370.0, 16920.0, 16940.0, 17200.0,
  17580.0, 17950.0, 18120.0, 18530.0, 18490.0, 18990.0, 18750.0, 18990.0, 18970.0, 19130.0, 18460.0, 18520.0,
  19260.0, 19470.0, 19630.0, 19470.0, 19610.0, 19650.0, 19550.0, 19690.0, 19570.0, 19920.0, 20160.0, 20970.0,
  19710.0, 18560.0, 15500.0, 7502.0, 240.0, 238.8, 237.5, 236.3, 235.3, 232.6, 229.7, 227.9, 500.0, 500.0],
  [595.4, 3778.0, 6375.0, 7536.0, 9130.0, 10890.0, 12160.0, 12940.0, 14210.0, 12120.0, 12990.0, 14270.0,
  14590.0, 15200.0, 16060.0, 16820.0, 17370.0, 17360.0, 17620.0, 18000.0, 18380.0, 18540.0, 18970.0, 18930.0,
  19460.0, 19230.0, 19480.0, 19470.0, 19640.0, 18940.0, 19000.0, 19750.0, 19980.0, 20150.0, 19980.0, 20130.0,
  20170.0, 20060.0, 20220.0, 20090.0, 20460.0, 20750.0, 21710.0, 20500.0, 19390.0, 16200.0, 7812.0, 245.9,
  244.6, 243.2, 242.0, 240.9, 238.0, 234.9, 233.1, 500.0, 500.0], [575.6, 3704.0, 6268.0, 7413.0, 8968.0,
  10670.0, 11890.0, 12640.0, 13920.0, 11710.0, 12460.0, 13820.0, 14080.0, 14660.0, 15500.0, 16220.0, 16740.0,
  16720.0, 16970.0, 17330.0, 17680.0, 17840.0, 18270.0, 18230.0, 18760.0, 18540.0, 18790.0, 18780.0, 18950.0,
  18270.0, 18330.0, 19050.0, 19280.0, 19440.0, 19280.0, 19430.0, 19470.0, 19360.0, 19520.0, 19390.0, 19760.0,
  20070.0, 21090.0, 19990.0, 18960.0, 15860.0, 7494.0, 244.7, 243.4, 242.0, 240.8, 239.6, 236.7, 233.5, 231.7,
  500.0, 500.0], [450.7, 3245.0, 5599.0, 6649.0, 8063.0, 9604.0, 10700.0, 11350.0, 12510.0, 10420.0, 11010.0,
  12280.0, 12530.0, 13140.0, 14030.0, 14720.0, 15190.0, 15160.0, 15390.0, 15710.0, 16040.0, 16180.0, 16570.0,
  16550.0, 17040.0, 16850.0, 17080.0, 17070.0, 17230.0, 16600.0, 16660.0, 17310.0, 17530.0, 17680.0, 17530.0,
  17660.0, 17700.0, 17610.0, 17750.0, 17630.0, 17970.0, 18280.0, 19280.0, 18340.0, 17420.0, 14590.0, 6615.0,
  236.8, 235.6, 234.2, 233.0, 232.0, 229.2, 226.2, 224.4, 500.0, 500.0], [288.5, 2638.0, 4715.0, 5639.0, 6868.0,
  8198.0, 9128.0, 9670.0, 10660.0, 8754.0, 9150.0, 10280.0, 10530.0, 11180.0, 12130.0, 12800.0, 13200.0,
  13170.0, 13350.0, 13640.0, 13920.0, 14050.0, 14400.0, 14390.0, 14830.0, 14670.0, 14880.0, 14880.0, 15020.0,
  14460.0, 14510.0, 15080.0, 15280.0, 15410.0, 15280.0, 15400.0, 15430.0, 15350.0, 15480.0, 15370.0, 15680.0,
  15980.0, 16940.0, 16190.0, 15420.0, 12930.0, 5480.0, 226.5, 225.3, 224.1, 222.9, 222.0, 219.4, 216.6, 214.8,
  500.0, 500.0], [216.2, 1617.0, 3226.0, 3940.0, 4879.0, 5885.0, 6578.0, 6968.0, 7696.0, 6164.0, 6385.0, 7214.0,
  7371.0, 7855.0, 8589.0, 9163.0, 9541.0, 9508.0, 9695.0, 9964.0, 10250.0, 10390.0, 10750.0, 10760.0, 11210.0,
  11090.0, 11300.0, 11310.0, 11470.0, 10920.0, 10970.0, 11540.0, 11760.0, 11870.0, 11770.0, 11870.0, 11890.0,
  11820.0, 11940.0, 11850.0, 12090.0, 12350.0, 13170.0, 12660.0, 12110.0, 9820.0, 3660.0, 216.1, 214.9, 213.7,
  212.6, 211.7, 209.2, 206.4, 204.7, 500.0, 500.0], [210.5, 873.1, 2091.0, 2631.0, 3337.0, 4101.0, 4618.0,
  4895.0, 5416.0, 4181.0, 4287.0, 4847.0, 4895.0, 5182.0, 5652.0, 6096.0, 6432.0, 6374.0, 6531.0, 6754.0,
  7018.0, 7153.0, 7500.0, 7506.0, 7936.0, 7818.0, 8032.0, 8040.0, 8192.0, 7666.0, 7712.0, 8277.0, 8513.0,
  8650.0, 8545.0, 8665.0, 8692.0, 8622.0, 8747.0, 8652.0, 8925.0, 9255.0, 9997.0, 9660.0, 9248.0, 6997.0,
  2165.0, 210.4, 209.2, 208.0, 206.9, 206.0, 203.5, 200.8, 199.1, 500.0, 500.0]],
 'pc': [0.03308, 0.1907, 0.658, 0.9204, 1.079, 1.264, 1.501, 2.022, 5.542, 5.743, 6.249, 6.662, 6.895, 7.026, 7.23,
  7.343, 7.482, 7.534, 7.548, 7.571, 7.568, 7.574, 7.584, 7.558, 7.579, 7.54, 7.568, 7.562, 7.572, 7.545, 7.542,
  7.62, 7.605, 7.611, 7.621, 7.615, 7.615, 7.59, 7.609, 7.565, 7.201, 6.099, 4.935, 3.812, 2.926, 1.948, 1.301,
  1.024, 0.9136, 0.7525, 0.6259, 0.5622, 0.3959, 0.1725, 0.07382, 0.0, 0.0],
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
    with open("sec_cyct.inp", "w") as f:
        f.write("*Equation\n")
        for p, q, e in pairs:
            f.write("2\n%d, 11, 1., %d, 11, -1.\n" % (p, q))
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
        f.write("*Include, input=sec_cyct.inp\n")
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
                if n == "P4":
                    f.write("*Controls, parameters=field\n0.005, 0.5\n")
                f.write("*Temperature, file=%s, bstep=%s, estep=%s\n" % (heat, n[1], n[1]))
                if c == 0 and n == "P1":
                    f.write("*Dsload, amplitude=APG\n")
                    hotlines(f, hot, pf, "pg")
                    f.write("*Dsload, amplitude=APC\n")
                    for z in range(Z):
                        f.write("CZ%d, P, 1.\n" % z)
                f.write("*Output, field, name=FP, frequency=1\n*Element Output, elset=PROBE\nS, PE, PEEQ\n*Node Output, nset=PROBEN\nNT\n")
                f.write("*Output, field, name=FA, number interval=2\n*Node Output\nU, NT\n*Element Output, position=NODES\nS, MISES, PEEQ\n")
                f.write("*Restart, write, number interval=1\n*End Step\n" if n == "P4" else "*End Step\n")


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
