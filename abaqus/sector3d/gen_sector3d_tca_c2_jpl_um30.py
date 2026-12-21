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
 'hg': [2892.0, 2944.0, 3005.0, 3068.0, 3133.0, 3200.0, 3260.0, 3323.0, 3388.0, 3455.0, 3525.0, 3598.0, 3686.0,
  3809.0, 3936.0, 4068.0, 4207.0, 4352.0, 4451.0, 4547.0, 4640.0, 4732.0, 4818.0, 5028.0, 5308.0, 5587.0,
  5864.0, 6137.0, 6409.0, 6610.0, 6674.0, 6733.0, 6787.0, 6835.0, 6876.0, 6918.0, 6979.0, 7033.0, 7081.0,
  7122.0, 7157.0, 7184.0, 7204.0, 7217.0, 7222.0, 7219.0, 7220.0, 7220.0, 7212.0, 7196.0, 7173.0, 7086.0,
  6878.0, 6615.0, 6482.0, 6614.0, 7102.0, 7084.0, 7026.0, 6625.0, 6186.0, 6016.0, 5912.0, 5815.0, 5814.0,
  5810.0, 5700.0, 5253.0, 4813.0, 4617.0, 4655.0, 4688.0, 4714.0, 4605.0, 4489.0, 4379.0, 4277.0, 4179.0,
  4085.0, 3995.0, 3909.0, 3826.0, 3747.0, 3671.0, 3597.0, 3526.0, 3458.0, 3393.0, 3329.0, 3268.0, 3209.0,
  3153.0, 3096.0, 3040.0, 2986.0, 2934.0, 2885.0, 2839.0, 2795.0, 2752.0, 2711.0],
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
 'ss': [[15800.2, 340.266, 7.32392], [23635.9, 334.092, 7.36272], [23100.3, 330.307, 7.49553], [22513.2, 328.041,
  7.58222], [21909.0, 326.153, 7.6576], [18601.6, 323.817, 7.77214], [12792.5, 319.967, 7.89062], [8960.64,
  313.946, 7.95435]],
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
 'tb': [[293.15, 293.15, 293.15, 293.19, 293.71, 294.65, 295.69, 296.81, 298.17, 301.22, 305.24, 309.36, 313.22,
  316.72, 319.65, 322.18, 324.28, 326.23, 328.06, 330.79, 332.78, 334.39, 335.29, 336.24, 336.78, 337.19,
  337.18, 337.67, 337.95, 338.44, 338.91, 340.19, 340.49, 341.2, 341.62, 341.25, 341.51, 341.75, 341.33, 341.45,
  341.19, 339.48, 334.59, 328.65, 323.83, 320.32, 311.43, 301.65, 305.91, 310.24, 314.51, 318.74, 330.24, 343.3,
  351.77, 293.15, 293.15], [293.15, 293.15, 293.15, 293.2, 293.7, 294.55, 295.48, 296.46, 297.68, 300.47,
  303.92, 307.44, 310.71, 313.69, 316.16, 318.27, 320.05, 321.61, 323.2, 325.5, 327.25, 328.64, 329.45, 330.28,
  330.87, 331.31, 331.27, 331.75, 332.08, 332.39, 332.88, 334.11, 334.47, 335.23, 335.64, 335.29, 335.53,
  335.72, 335.37, 335.46, 335.25, 333.86, 329.66, 324.48, 320.25, 317.05, 307.79, 299.36, 303.85, 308.68,
  313.38, 317.83, 329.67, 342.71, 350.93, 293.15, 293.15], [293.15, 293.15, 293.15, 293.19, 293.61, 294.31,
  295.09, 295.91, 296.95, 299.22, 302.06, 305.08, 307.87, 310.48, 312.69, 314.61, 316.26, 317.66, 319.16,
  321.33, 323.07, 324.43, 325.28, 326.13, 326.81, 327.31, 327.32, 327.8, 328.18, 328.41, 328.88, 330.1, 330.52,
  331.29, 331.66, 331.36, 331.58, 331.76, 331.47, 331.53, 331.38, 330.29, 326.82, 322.31, 318.5, 315.49, 305.97,
  298.9, 303.48, 308.5, 313.37, 317.84, 329.63, 342.49, 350.52, 293.15, 293.15], [293.15, 293.15, 293.15,
  293.18, 293.53, 294.12, 294.79, 295.5, 296.4, 298.27, 300.67, 303.36, 305.81, 308.19, 310.24, 312.06, 313.64,
  314.95, 316.41, 318.53, 320.3, 321.66, 322.56, 323.44, 324.19, 324.75, 324.79, 325.28, 325.68, 325.85, 326.31,
  327.53, 328.0, 328.77, 329.11, 328.85, 329.06, 329.22, 328.98, 329.01, 328.91, 328.04, 325.08, 321.03, 317.5,
  314.62, 304.95, 298.74, 303.33, 308.44, 313.39, 317.82, 329.49, 342.18, 350.1, 293.15, 293.15], [293.15,
  293.15, 293.15, 293.18, 293.46, 293.95, 294.53, 295.15, 295.94, 297.49, 299.5, 301.93, 304.12, 306.31, 308.24,
  309.99, 311.53, 312.76, 314.2, 316.3, 318.08, 319.46, 320.4, 321.31, 322.12, 322.71, 322.79, 323.28, 323.71,
  323.84, 324.28, 325.5, 326.01, 326.78, 327.1, 326.87, 327.07, 327.22, 327.02, 327.03, 326.96, 326.27, 323.73,
  320.06, 316.76, 313.96, 304.19, 298.68, 303.34, 308.53, 313.57, 317.96, 329.58, 342.3, 350.32, 293.15,
  293.15], [293.15, 293.15, 293.15, 293.17, 293.37, 293.76, 294.23, 294.75, 295.4, 296.58, 298.14, 300.27,
  302.16, 304.14, 305.94, 307.6, 309.09, 310.24, 311.66, 313.73, 315.53, 316.93, 317.92, 318.86, 319.73, 320.37,
  320.48, 320.98, 321.43, 321.51, 321.94, 323.16, 323.71, 324.48, 324.78, 324.59, 324.77, 324.91, 324.75,
  324.75, 324.72, 324.23, 322.18, 318.95, 315.91, 313.2, 303.31, 298.62, 303.38, 308.67, 313.81, 318.17, 329.76,
  342.57, 350.74, 293.15, 293.15], [293.15, 293.15, 293.15, 293.16, 293.28, 293.54, 293.87, 294.25, 294.73,
  295.49, 296.5, 298.13, 299.55, 301.15, 302.7, 304.18, 305.54, 306.52, 307.84, 309.77, 311.53, 312.91, 313.94,
  314.89, 315.85, 316.53, 316.71, 317.22, 317.72, 317.72, 318.14, 319.36, 319.98, 320.75, 321.01, 320.88,
  321.04, 321.15, 321.06, 321.03, 321.06, 320.84, 319.46, 316.85, 314.24, 311.7, 301.75, 298.56, 303.89, 309.41,
  314.76, 319.5, 332.27, 346.66, 356.01, 293.15, 293.15], [293.15, 293.15, 293.15, 293.15, 293.21, 293.35,
  293.54, 293.77, 294.06, 294.41, 294.89, 295.93, 296.78, 297.84, 298.96, 300.08, 301.13, 301.8, 302.82, 304.34,
  305.82, 306.99, 307.97, 308.8, 309.79, 310.42, 310.67, 311.13, 311.67, 311.52, 311.93, 313.14, 313.81, 314.57,
  314.77, 314.73, 314.87, 314.93, 314.93, 314.86, 314.99, 315.08, 314.5, 312.64, 310.62, 308.26, 298.76, 298.36,
  304.31, 310.3, 316.12, 321.28, 335.2, 351.06, 361.48, 293.15, 293.15]],
 'hc': [[240.0, 1414.0, 2607.0, 3142.0, 3962.0, 5025.0, 5827.0, 6367.0, 7263.0, 6396.0, 7325.0, 8561.0, 9071.0,
  9781.0, 10640.0, 11410.0, 12020.0, 12190.0, 12540.0, 13070.0, 13450.0, 13660.0, 14020.0, 14050.0, 14440.0,
  14270.0, 14450.0, 14450.0, 14570.0, 14090.0, 14150.0, 14720.0, 14880.0, 15020.0, 14900.0, 14980.0, 15020.0,
  14950.0, 15030.0, 14940.0, 15200.0, 15250.0, 15600.0, 14320.0, 13190.0, 10610.0, 4690.0, 214.4, 213.2, 212.0,
  210.9, 209.9, 207.2, 204.2, 202.4, 500.0, 500.0], [524.3, 3412.0, 5843.0, 6934.0, 8487.0, 10260.0, 11590.0,
  12460.0, 13590.0, 12320.0, 13150.0, 14550.0, 15140.0, 16010.0, 17110.0, 18090.0, 18860.0, 18990.0, 19400.0,
  20020.0, 20560.0, 20860.0, 21400.0, 21430.0, 22050.0, 21800.0, 22060.0, 22070.0, 22260.0, 21510.0, 21590.0,
  22470.0, 22730.0, 22960.0, 22790.0, 22900.0, 22970.0, 22860.0, 22990.0, 22850.0, 23250.0, 23380.0, 24050.0,
  22200.0, 20630.0, 17070.0, 8598.0, 239.5, 238.2, 236.7, 235.3, 234.1, 231.0, 227.7, 225.7, 500.0, 500.0],
  [595.4, 3778.0, 6375.0, 7539.0, 9167.0, 11010.0, 12370.0, 13240.0, 14420.0, 12820.0, 13700.0, 14990.0,
  15520.0, 16350.0, 17440.0, 18400.0, 19160.0, 19280.0, 19680.0, 20290.0, 20870.0, 21160.0, 21730.0, 21760.0,
  22430.0, 22200.0, 22480.0, 22490.0, 22700.0, 21910.0, 22000.0, 22890.0, 23170.0, 23410.0, 23240.0, 23360.0,
  23420.0, 23310.0, 23450.0, 23300.0, 23730.0, 23940.0, 24790.0, 23030.0, 21480.0, 17810.0, 8861.0, 245.4,
  244.0, 242.5, 241.0, 239.8, 236.6, 233.3, 231.2, 500.0, 500.0], [575.6, 3704.0, 6268.0, 7415.0, 8998.0,
  10770.0, 12080.0, 12890.0, 14110.0, 12270.0, 13230.0, 14450.0, 14910.0, 15690.0, 16710.0, 17610.0, 18330.0,
  18440.0, 18820.0, 19390.0, 19970.0, 20260.0, 20810.0, 20850.0, 21510.0, 21310.0, 21590.0, 21610.0, 21810.0,
  21050.0, 21130.0, 21990.0, 22270.0, 22500.0, 22330.0, 22460.0, 22510.0, 22400.0, 22550.0, 22400.0, 22820.0,
  23070.0, 24030.0, 22420.0, 20970.0, 17420.0, 8466.0, 244.2, 242.8, 241.3, 239.8, 238.6, 235.5, 232.1, 230.1,
  500.0, 500.0], [450.7, 3245.0, 5599.0, 6650.0, 8088.0, 9684.0, 10850.0, 11580.0, 12730.0, 10890.0, 11680.0,
  12970.0, 13430.0, 14220.0, 15130.0, 15940.0, 16580.0, 16670.0, 17020.0, 17530.0, 18070.0, 18340.0, 18850.0,
  18890.0, 19500.0, 19340.0, 19590.0, 19610.0, 19810.0, 19100.0, 19170.0, 19960.0, 20220.0, 20440.0, 20270.0,
  20400.0, 20450.0, 20340.0, 20490.0, 20350.0, 20730.0, 21000.0, 21950.0, 20560.0, 19270.0, 16020.0, 7467.0,
  236.4, 235.0, 233.5, 232.0, 230.9, 227.9, 224.6, 222.7, 500.0, 500.0], [288.5, 2638.0, 4715.0, 5640.0, 6887.0,
  8260.0, 9251.0, 9860.0, 10910.0, 9106.0, 9678.0, 11050.0, 11520.0, 12340.0, 13110.0, 13800.0, 14360.0,
  14420.0, 14730.0, 15180.0, 15650.0, 15900.0, 16350.0, 16400.0, 16940.0, 16810.0, 17040.0, 17070.0, 17240.0,
  16620.0, 16680.0, 17370.0, 17610.0, 17800.0, 17650.0, 17770.0, 17800.0, 17710.0, 17850.0, 17720.0, 18070.0,
  18340.0, 19270.0, 18140.0, 17070.0, 14190.0, 6184.0, 226.1, 224.8, 223.3, 221.9, 220.8, 217.9, 214.8, 212.9,
  500.0, 500.0], [216.2, 1617.0, 3226.0, 3941.0, 4890.0, 5924.0, 6656.0, 7094.0, 7888.0, 6395.0, 6720.0, 7773.0,
  8094.0, 8747.0, 9458.0, 10110.0, 10650.0, 10700.0, 11030.0, 11480.0, 11930.0, 12120.0, 12480.0, 12520.0,
  12950.0, 12860.0, 13040.0, 13070.0, 13210.0, 12730.0, 12770.0, 13300.0, 13500.0, 13640.0, 13530.0, 13620.0,
  13650.0, 13580.0, 13690.0, 13590.0, 13860.0, 14120.0, 14930.0, 14160.0, 13370.0, 11140.0, 4168.0, 215.7,
  214.3, 212.8, 211.4, 210.3, 207.3, 204.0, 202.3, 500.0, 500.0], [210.5, 873.1, 2091.0, 2631.0, 3342.0, 4119.0,
  4655.0, 4957.0, 5515.0, 4303.0, 4452.0, 5114.0, 5241.0, 5648.0, 6267.0, 6864.0, 7352.0, 7359.0, 7637.0,
  8037.0, 8468.0, 8679.0, 9055.0, 9108.0, 9499.0, 9429.0, 9581.0, 9598.0, 9720.0, 9335.0, 9374.0, 9776.0,
  9935.0, 10050.0, 9953.0, 10040.0, 10060.0, 9996.0, 10090.0, 10010.0, 10230.0, 10470.0, 11200.0, 10710.0,
  10180.0, 8289.0, 2438.0, 210.0, 208.5, 206.9, 205.5, 204.3, 201.2, 197.7, 196.1, 500.0, 500.0]],
 'pc': [0.03308, 0.1907, 0.658, 0.9204, 1.079, 1.265, 1.506, 2.034, 5.571, 5.771, 6.292, 6.664, 6.896, 7.029, 7.236,
  7.35, 7.492, 7.545, 7.56, 7.587, 7.586, 7.594, 7.607, 7.581, 7.604, 7.565, 7.594, 7.588, 7.598, 7.569, 7.566,
  7.647, 7.633, 7.639, 7.648, 7.642, 7.643, 7.617, 7.636, 7.592, 7.23, 6.128, 4.964, 3.833, 2.94, 1.956, 1.307,
  1.023, 0.9136, 0.7525, 0.6259, 0.5622, 0.3959, 0.1725, 0.07383, 0.0, 0.0],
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
