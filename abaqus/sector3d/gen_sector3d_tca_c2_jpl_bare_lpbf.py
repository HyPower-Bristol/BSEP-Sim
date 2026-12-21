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
 'hg': [3470.0, 3545.0, 3632.0, 3724.0, 3819.0, 3918.0, 4007.0, 4100.0, 4198.0, 4301.0, 4408.0, 4520.0, 4657.0,
  4852.0, 5056.0, 5272.0, 5502.0, 5748.0, 5919.0, 6086.0, 6252.0, 6416.0, 6564.0, 6948.0, 7483.0, 8038.0,
  8601.0, 9181.0, 9777.0, 10230.0, 10370.0, 10510.0, 10640.0, 10750.0, 10850.0, 10950.0, 11100.0, 11230.0,
  11350.0, 11450.0, 11540.0, 11600.0, 11650.0, 11690.0, 11700.0, 11700.0, 11700.0, 11700.0, 11680.0, 11640.0,
  11590.0, 11390.0, 10880.0, 10260.0, 9963.0, 10270.0, 11480.0, 11410.0, 11240.0, 10260.0, 9266.0, 8912.0,
  8707.0, 8511.0, 8515.0, 8514.0, 8285.0, 7378.0, 6545.0, 6197.0, 6280.0, 6350.0, 6401.0, 6204.0, 5998.0,
  5805.0, 5632.0, 5468.0, 5313.0, 5166.0, 5027.0, 4896.0, 4770.0, 4651.0, 4537.0, 4428.0, 4324.0, 4225.0,
  4130.0, 4039.0, 3952.0, 3869.0, 3788.0, 3711.0, 3637.0, 3566.0, 3496.0, 3426.0, 3359.0, 3295.0, 3234.0],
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
 'ss': [[17310.4, 349.454, 7.34311], [25668.1, 341.924, 7.38263], [24830.9, 336.925, 7.51711], [24026.0, 333.877,
  7.60475], [23238.5, 331.347, 7.68085], [19590.7, 328.267, 7.79626], [13338.0, 323.424, 7.91547], [10033.7,
  316.284, 7.97531]],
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
 'tb': [[293.15, 293.15, 293.15, 293.21, 294.12, 295.66, 297.34, 299.07, 301.12, 305.8, 311.42, 316.72, 321.67,
  325.86, 329.26, 332.16, 334.41, 336.55, 338.5, 341.26, 343.17, 344.8, 345.59, 346.47, 346.82, 347.07, 346.98,
  347.47, 347.68, 348.3, 348.84, 350.17, 350.28, 350.99, 351.48, 350.94, 351.24, 351.52, 350.94, 351.11, 350.73,
  348.35, 341.67, 333.99, 328.2, 324.29, 315.08, 303.26, 307.89, 312.86, 317.85, 322.55, 335.26, 349.62, 358.96,
  293.15, 293.15], [293.15, 293.15, 293.15, 293.23, 294.12, 295.53, 297.03, 298.57, 300.43, 304.73, 309.53,
  314.13, 318.29, 321.83, 324.69, 327.1, 329.02, 330.74, 332.46, 334.79, 336.48, 337.89, 338.59, 339.37, 339.8,
  340.12, 340.0, 340.5, 340.77, 341.2, 341.76, 343.02, 343.2, 343.98, 344.44, 343.94, 344.21, 344.44, 343.94,
  344.08, 343.75, 341.76, 335.95, 329.22, 324.11, 320.58, 310.8, 300.3, 305.85, 311.97, 317.83, 323.43, 338.28,
  354.59, 364.91, 293.15, 293.15], [293.15, 293.15, 293.15, 293.22, 293.95, 295.12, 296.36, 297.64, 299.21,
  302.72, 306.64, 310.6, 314.15, 317.25, 319.82, 322.04, 323.86, 325.4, 327.06, 329.31, 331.02, 332.43, 333.22,
  334.04, 334.58, 334.99, 334.92, 335.42, 335.75, 336.06, 336.6, 337.85, 338.13, 338.91, 339.31, 338.88, 339.13,
  339.32, 338.92, 339.02, 338.77, 337.19, 332.38, 326.56, 322.0, 318.67, 308.51, 299.65, 305.49, 311.86, 317.86,
  323.7, 339.15, 356.05, 366.65, 293.15, 293.15], [293.15, 293.15, 293.15, 293.21, 293.81, 294.78, 295.83,
  296.92, 298.27, 301.16, 304.45, 307.97, 311.1, 313.91, 316.31, 318.44, 320.22, 321.67, 323.32, 325.56, 327.31,
  328.76, 329.62, 330.49, 331.13, 331.6, 331.57, 332.06, 332.43, 332.67, 333.18, 334.44, 334.78, 335.57, 335.92,
  335.55, 335.77, 335.95, 335.61, 335.68, 335.49, 334.22, 330.14, 324.97, 320.76, 317.56, 307.18, 299.39,
  305.29, 311.67, 317.65, 323.5, 338.95, 355.86, 366.46, 293.15, 293.15], [293.15, 293.15, 293.15, 293.2,
  293.67, 294.47, 295.36, 296.29, 297.45, 299.81, 302.58, 305.74, 308.54, 311.13, 313.41, 315.48, 317.24,
  318.63, 320.27, 322.52, 324.32, 325.8, 326.72, 327.63, 328.35, 328.88, 328.88, 329.37, 329.77, 329.94, 330.43,
  331.68, 332.09, 332.87, 333.19, 332.87, 333.07, 333.24, 332.95, 332.99, 332.85, 331.83, 328.38, 323.73,
  319.81, 316.72, 306.19, 299.27, 305.11, 311.44, 317.42, 323.07, 338.04, 354.51, 364.93, 293.15, 293.15],
  [293.15, 293.15, 293.15, 293.18, 293.51, 294.11, 294.81, 295.56, 296.5, 298.24, 300.41, 303.17, 305.58,
  307.91, 310.06, 312.07, 313.79, 315.11, 316.75, 319.0, 320.87, 322.38, 323.36, 324.32, 325.13, 325.73, 325.77,
  326.26, 326.69, 326.79, 327.26, 328.5, 328.97, 329.76, 330.04, 329.77, 329.96, 330.1, 329.87, 329.88, 329.81,
  329.09, 326.34, 322.3, 318.72, 315.76, 305.05, 299.14, 304.92, 311.18, 317.14, 322.54, 336.89, 352.79, 362.98,
  293.15, 293.15], [293.15, 293.15, 293.15, 293.17, 293.35, 293.73, 294.19, 294.72, 295.38, 296.43, 297.81,
  299.9, 301.71, 303.62, 305.48, 307.3, 308.89, 310.04, 311.58, 313.73, 315.58, 317.09, 318.16, 319.16, 320.09,
  320.75, 320.88, 321.37, 321.86, 321.86, 322.3, 323.56, 324.11, 324.89, 325.12, 324.93, 325.09, 325.21, 325.07,
  325.04, 325.04, 324.69, 322.88, 319.69, 316.66, 313.89, 303.07, 299.01, 305.19, 311.49, 317.52, 323.06,
  337.94, 354.73, 365.67, 293.15, 293.15], [293.15, 293.15, 293.15, 293.15, 293.23, 293.41, 293.66, 293.95,
  294.33, 294.78, 295.39, 296.68, 297.73, 299.01, 300.36, 301.72, 302.95, 303.73, 304.93, 306.68, 308.29,
  309.59, 310.64, 311.54, 312.54, 313.17, 313.39, 313.85, 314.37, 314.2, 314.62, 315.88, 316.52, 317.29, 317.46,
  317.37, 317.5, 317.56, 317.53, 317.46, 317.57, 317.63, 316.85, 314.64, 312.37, 309.83, 299.49, 298.73, 305.33,
  311.88, 318.19, 323.91, 339.34, 356.91, 368.49, 293.15, 293.15]],
 'hc': [[240.0, 1414.0, 2607.0, 3146.0, 4044.0, 5234.0, 6180.0, 6873.0, 7964.0, 7368.0, 8369.0, 9623.0, 10320.0,
  11190.0, 12190.0, 13090.0, 13680.0, 13830.0, 14150.0, 14610.0, 15000.0, 15220.0, 15590.0, 15590.0, 15990.0,
  15780.0, 15960.0, 15960.0, 16070.0, 15560.0, 15630.0, 16250.0, 16390.0, 16530.0, 16410.0, 16470.0, 16520.0,
  16450.0, 16510.0, 16430.0, 16690.0, 16670.0, 16810.0, 15190.0, 13920.0, 11240.0, 5273.0, 214.0, 212.8, 211.4,
  210.2, 209.0, 206.1, 202.9, 201.3, 500.0, 500.0], [524.3, 3412.0, 5843.0, 6944.0, 8621.0, 10600.0, 12130.0,
  12970.0, 14230.0, 13210.0, 14240.0, 15870.0, 16650.0, 17700.0, 18960.0, 20080.0, 20930.0, 21100.0, 21560.0,
  22200.0, 22770.0, 23070.0, 23630.0, 23620.0, 24260.0, 23960.0, 24220.0, 24230.0, 24430.0, 23630.0, 23730.0,
  24660.0, 24900.0, 25130.0, 24950.0, 25040.0, 25110.0, 25000.0, 25110.0, 24970.0, 25380.0, 25420.0, 25770.0,
  23440.0, 21590.0, 17830.0, 9397.0, 239.3, 237.6, 235.8, 234.2, 232.7, 229.0, 224.9, 223.2, 500.0, 500.0],
  [595.4, 3778.0, 6375.0, 7548.0, 9284.0, 11310.0, 12840.0, 13750.0, 14900.0, 13720.0, 14580.0, 16130.0,
  16830.0, 17820.0, 19050.0, 20160.0, 21020.0, 21150.0, 21620.0, 22270.0, 22860.0, 23190.0, 23780.0, 23790.0,
  24460.0, 24170.0, 24450.0, 24470.0, 24680.0, 23850.0, 23950.0, 24920.0, 25180.0, 25420.0, 25220.0, 25340.0,
  25400.0, 25280.0, 25410.0, 25260.0, 25700.0, 25820.0, 26400.0, 24220.0, 22410.0, 18520.0, 9556.0, 245.2,
  243.5, 241.6, 239.9, 238.3, 234.3, 230.0, 228.4, 500.0, 500.0], [575.6, 3704.0, 6268.0, 7422.0, 9092.0,
  11020.0, 12460.0, 13400.0, 14500.0, 13210.0, 13960.0, 15400.0, 16010.0, 16910.0, 18050.0, 19090.0, 19910.0,
  20010.0, 20470.0, 21100.0, 21680.0, 22010.0, 22600.0, 22630.0, 23290.0, 23040.0, 23310.0, 23330.0, 23540.0,
  22730.0, 22830.0, 23770.0, 24040.0, 24270.0, 24070.0, 24190.0, 24250.0, 24130.0, 24270.0, 24120.0, 24550.0,
  24730.0, 25460.0, 23510.0, 21830.0, 18060.0, 9046.0, 244.1, 242.3, 240.4, 238.7, 237.1, 233.2, 228.9, 227.2,
  500.0, 500.0], [450.7, 3245.0, 5599.0, 6656.0, 8157.0, 9874.0, 11150.0, 11980.0, 13070.0, 11640.0, 12350.0,
  13840.0, 14410.0, 15190.0, 16200.0, 17130.0, 17860.0, 17950.0, 18380.0, 18950.0, 19490.0, 19800.0, 20340.0,
  20380.0, 20990.0, 20780.0, 21040.0, 21050.0, 21250.0, 20510.0, 20600.0, 21440.0, 21700.0, 21920.0, 21730.0,
  21850.0, 21900.0, 21790.0, 21920.0, 21780.0, 22180.0, 22390.0, 23180.0, 21500.0, 20020.0, 16580.0, 7961.0,
  236.2, 234.5, 232.7, 231.1, 229.6, 225.9, 221.8, 220.2, 500.0, 500.0], [288.5, 2638.0, 4715.0, 5643.0, 6928.0,
  8373.0, 9444.0, 10130.0, 11210.0, 9598.0, 10290.0, 11850.0, 12370.0, 13000.0, 13860.0, 14660.0, 15280.0,
  15360.0, 15740.0, 16230.0, 16730.0, 17000.0, 17480.0, 17530.0, 18090.0, 17930.0, 18160.0, 18180.0, 18350.0,
  17700.0, 17770.0, 18490.0, 18730.0, 18920.0, 18760.0, 18870.0, 18910.0, 18810.0, 18940.0, 18810.0, 19170.0,
  19410.0, 20250.0, 18900.0, 17670.0, 14670.0, 6579.0, 226.0, 224.4, 222.6, 221.1, 219.7, 216.3, 212.5, 210.9,
  500.0, 500.0], [216.2, 1617.0, 3226.0, 3942.0, 4907.0, 5973.0, 6748.0, 7225.0, 8070.0, 6633.0, 7075.0, 8259.0,
  8634.0, 9193.0, 9974.0, 10740.0, 11340.0, 11420.0, 11800.0, 12200.0, 12580.0, 12800.0, 13180.0, 13220.0,
  13670.0, 13560.0, 13750.0, 13760.0, 13910.0, 13400.0, 13450.0, 14010.0, 14210.0, 14350.0, 14220.0, 14320.0,
  14340.0, 14270.0, 14380.0, 14270.0, 14550.0, 14800.0, 15590.0, 14670.0, 13800.0, 11470.0, 4411.0, 215.6,
  214.0, 212.3, 210.8, 209.5, 206.1, 202.3, 200.8, 500.0, 500.0], [210.5, 873.1, 2091.0, 2631.0, 3345.0, 4131.0,
  4680.0, 4996.0, 5577.0, 4375.0, 4550.0, 5263.0, 5438.0, 5897.0, 6579.0, 7253.0, 7779.0, 7807.0, 8136.0,
  8537.0, 8916.0, 9145.0, 9483.0, 9519.0, 9864.0, 9783.0, 9933.0, 9944.0, 10060.0, 9665.0, 9705.0, 10140.0,
  10300.0, 10420.0, 10310.0, 10390.0, 10410.0, 10350.0, 10440.0, 10360.0, 10580.0, 10830.0, 11560.0, 10990.0,
  10420.0, 8565.0, 2536.0, 209.9, 208.2, 206.6, 205.0, 203.7, 200.3, 196.5, 195.0, 500.0, 500.0]],
 'pc': [0.03307, 0.1907, 0.658, 0.9203, 1.079, 1.267, 1.513, 2.051, 5.591, 5.798, 6.292, 6.664, 6.898, 7.032, 7.24,
  7.357, 7.5, 7.554, 7.57, 7.598, 7.6, 7.609, 7.623, 7.598, 7.623, 7.582, 7.612, 7.606, 7.616, 7.586, 7.583,
  7.667, 7.652, 7.659, 7.668, 7.662, 7.663, 7.637, 7.656, 7.611, 7.251, 6.149, 4.982, 3.843, 2.947, 1.96, 1.309,
  1.023, 0.9134, 0.7524, 0.6258, 0.5622, 0.3959, 0.1724, 0.0738, 0.0, 0.0],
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
  1.299], [1273.0, 95.0, 101.0, 0.432]],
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
