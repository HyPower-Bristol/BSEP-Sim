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
 'hg': [3469.0, 3540.0, 3624.0, 3713.0, 3809.0, 3910.0, 4002.0, 4098.0, 4197.0, 4300.0, 4409.0, 4522.0, 4657.0,
  4849.0, 5054.0, 5271.0, 5504.0, 5752.0, 5921.0, 6084.0, 6246.0, 6405.0, 6561.0, 6955.0, 7489.0, 8031.0,
  8590.0, 9167.0, 9770.0, 10240.0, 10390.0, 10510.0, 10630.0, 10750.0, 10840.0, 10950.0, 11090.0, 11230.0,
  11350.0, 11450.0, 11530.0, 11600.0, 11650.0, 11690.0, 11700.0, 11690.0, 11700.0, 11700.0, 11680.0, 11660.0,
  11630.0, 11320.0, 10550.0, 9555.0, 8923.0, 8959.0, 9827.0, 9667.0, 9495.0, 8651.0, 7827.0, 7567.0, 7411.0,
  7272.0, 7310.0, 7353.0, 7229.0, 6492.0, 5800.0, 5523.0, 5594.0, 5657.0, 5715.0, 5548.0, 5390.0, 5241.0,
  5099.0, 4964.0, 4838.0, 4718.0, 4605.0, 4496.0, 4392.0, 4292.0, 4196.0, 4105.0, 4018.0, 3933.0, 3853.0,
  3775.0, 3698.0, 3622.0, 3548.0, 3477.0, 3411.0, 3350.0, 3292.0, 3236.0, 3181.0, 3129.0, 3078.0],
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
 'ss': [[16379.9, 348.406, 7.34238], [25254.7, 340.875, 7.3772], [24553.3, 335.872, 7.50898], [23748.9, 332.815,
  7.59654], [23075.5, 330.232, 7.67247], [19490.6, 327.038, 7.79319], [13160.0, 322.368, 7.91568], [8775.33,
  315.413, 7.98065]],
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
 'tb': [[293.15, 293.15, 293.15, 293.21, 294.1, 295.6, 297.23, 298.91, 300.9, 305.47, 310.94, 316.11, 320.87, 324.94,
  328.27, 331.1, 333.32, 335.42, 337.34, 340.08, 341.99, 343.63, 344.44, 345.32, 345.7, 346.0, 345.91, 346.41,
  346.64, 347.24, 347.78, 349.1, 349.23, 349.95, 350.45, 349.91, 350.21, 350.48, 349.91, 350.08, 349.72, 347.41,
  340.92, 333.44, 327.76, 323.91, 314.68, 302.93, 307.63, 312.67, 317.72, 322.48, 335.37, 349.92, 359.38,
  293.15, 293.15], [293.15, 293.15, 293.15, 293.23, 294.09, 295.46, 296.91, 298.39, 300.19, 304.35, 309.01,
  313.48, 317.47, 320.93, 323.72, 326.08, 327.97, 329.65, 331.34, 333.65, 335.33, 336.73, 337.46, 338.23,
  338.68, 339.03, 338.92, 339.42, 339.71, 340.12, 340.67, 341.93, 342.14, 342.93, 343.39, 342.89, 343.16,
  343.38, 342.9, 343.03, 342.72, 340.81, 335.18, 328.65, 323.64, 320.15, 310.34, 300.14, 305.76, 311.92, 317.79,
  323.45, 338.48, 354.98, 365.41, 293.15, 293.15], [293.15, 293.15, 293.15, 293.22, 293.91, 295.02, 296.19,
  297.42, 298.91, 302.23, 305.97, 309.78, 313.14, 316.13, 318.64, 320.81, 322.61, 324.11, 325.74, 327.99,
  329.69, 331.11, 331.92, 332.75, 333.32, 333.76, 333.71, 334.2, 334.55, 334.84, 335.36, 336.62, 336.92, 337.72,
  338.12, 337.7, 337.94, 338.13, 337.74, 337.83, 337.61, 336.12, 331.55, 325.96, 321.51, 318.23, 308.06, 299.53,
  305.39, 311.7, 317.64, 323.51, 338.99, 355.95, 366.59, 293.15, 293.15], [293.15, 293.15, 293.15, 293.21,
  293.77, 294.68, 295.66, 296.69, 297.96, 300.67, 303.77, 307.15, 310.08, 312.79, 315.12, 317.2, 318.96, 320.36,
  321.98, 324.22, 325.97, 327.42, 328.31, 329.19, 329.84, 330.35, 330.34, 330.84, 331.22, 331.43, 331.93,
  333.19, 333.56, 334.36, 334.72, 334.36, 334.57, 334.74, 334.42, 334.48, 334.31, 333.13, 329.29, 324.35,
  320.27, 317.12, 306.74, 299.29, 305.16, 311.46, 317.39, 323.19, 338.5, 355.3, 365.85, 293.15, 293.15],
  [293.15, 293.15, 293.15, 293.19, 293.63, 294.36, 295.18, 296.06, 297.13, 299.3, 301.88, 304.9, 307.5, 309.99,
  312.2, 314.23, 315.94, 317.3, 318.91, 321.15, 322.95, 324.44, 325.38, 326.3, 327.04, 327.6, 327.63, 328.12,
  328.54, 328.69, 329.17, 330.42, 330.85, 331.64, 331.96, 331.65, 331.85, 332.0, 331.74, 331.77, 331.65, 330.73,
  327.52, 323.11, 319.32, 316.28, 305.75, 299.18, 304.93, 311.18, 317.09, 322.6, 337.2, 353.26, 363.42, 293.15,
  293.15], [293.15, 293.15, 293.15, 293.18, 293.47, 294.01, 294.64, 295.34, 296.2, 297.76, 299.74, 302.35,
  304.56, 306.79, 308.85, 310.81, 312.49, 313.77, 315.37, 317.61, 319.46, 320.98, 321.99, 322.95, 323.79,
  324.41, 324.48, 324.98, 325.43, 325.5, 325.96, 327.21, 327.7, 328.49, 328.77, 328.51, 328.7, 328.83, 328.63,
  328.62, 328.57, 327.95, 325.45, 321.65, 318.19, 315.28, 304.6, 299.06, 304.73, 310.91, 316.82, 322.04, 335.93,
  351.27, 361.09, 293.15, 293.15], [293.15, 293.15, 293.15, 293.16, 293.33, 293.66, 294.08, 294.56, 295.16,
  296.1, 297.32, 299.25, 300.9, 302.72, 304.49, 306.24, 307.78, 308.88, 310.36, 312.49, 314.31, 315.81, 316.9,
  317.9, 318.84, 319.53, 319.68, 320.19, 320.69, 320.67, 321.11, 322.38, 322.95, 323.73, 323.97, 323.78, 323.94,
  324.04, 323.92, 323.89, 323.91, 323.64, 322.02, 319.03, 316.12, 313.41, 302.64, 298.96, 305.15, 311.42,
  317.43, 322.94, 337.76, 354.5, 365.42, 293.15, 293.15], [293.15, 293.15, 293.15, 293.15, 293.22, 293.39,
  293.62, 293.89, 294.24, 294.65, 295.2, 296.41, 297.38, 298.59, 299.86, 301.16, 302.32, 303.06, 304.19, 305.88,
  307.43, 308.69, 309.73, 310.6, 311.6, 312.23, 312.46, 312.9, 313.43, 313.24, 313.65, 314.92, 315.56, 316.34,
  316.51, 316.43, 316.56, 316.61, 316.59, 316.51, 316.64, 316.74, 316.07, 313.97, 311.77, 309.26, 299.09,
  298.68, 305.29, 311.87, 318.22, 323.93, 339.35, 356.89, 368.46, 293.15, 293.15]],
 'hc': [[253.0, 1468.0, 2748.0, 3326.0, 4269.0, 5486.0, 6447.0, 7134.0, 8221.0, 7590.0, 8681.0, 9912.0, 10570.0,
  11420.0, 12390.0, 13280.0, 13890.0, 14050.0, 14370.0, 14840.0, 15230.0, 15460.0, 15840.0, 15850.0, 16260.0,
  16050.0, 16230.0, 16230.0, 16350.0, 15840.0, 15900.0, 16530.0, 16670.0, 16820.0, 16700.0, 16760.0, 16810.0,
  16740.0, 16810.0, 16720.0, 16990.0, 16980.0, 17150.0, 15520.0, 14230.0, 11540.0, 5453.0, 214.8, 213.5, 212.2,
  210.9, 209.8, 206.8, 203.5, 201.9, 500.0, 500.0], [547.0, 3506.0, 5979.0, 7099.0, 8796.0, 10790.0, 12330.0,
  13170.0, 14400.0, 13350.0, 14370.0, 15990.0, 16750.0, 17790.0, 19050.0, 20170.0, 21020.0, 21190.0, 21640.0,
  22280.0, 22870.0, 23170.0, 23730.0, 23720.0, 24360.0, 24070.0, 24340.0, 24350.0, 24560.0, 23750.0, 23850.0,
  24790.0, 25030.0, 25270.0, 25090.0, 25180.0, 25250.0, 25140.0, 25250.0, 25110.0, 25530.0, 25580.0, 25980.0,
  23670.0, 21810.0, 18020.0, 9477.0, 241.0, 239.4, 237.5, 235.9, 234.4, 230.6, 226.4, 224.8, 500.0, 500.0],
  [595.4, 3778.0, 6375.0, 7547.0, 9270.0, 11270.0, 12780.0, 13700.0, 14840.0, 13630.0, 14450.0, 15960.0,
  16610.0, 17580.0, 18780.0, 19860.0, 20710.0, 20830.0, 21290.0, 21940.0, 22520.0, 22850.0, 23440.0, 23460.0,
  24120.0, 23850.0, 24130.0, 24150.0, 24360.0, 23540.0, 23640.0, 24590.0, 24860.0, 25110.0, 24910.0, 25030.0,
  25090.0, 24970.0, 25100.0, 24950.0, 25390.0, 25520.0, 26160.0, 24050.0, 22280.0, 18420.0, 9428.0, 245.3,
  243.5, 241.6, 239.9, 238.4, 234.3, 230.0, 228.4, 500.0, 500.0], [549.9, 3647.0, 6184.0, 7326.0, 8966.0,
  10850.0, 12260.0, 13180.0, 14280.0, 12940.0, 13660.0, 15110.0, 15670.0, 16530.0, 17630.0, 18640.0, 19440.0,
  19540.0, 19980.0, 20610.0, 21170.0, 21490.0, 22070.0, 22120.0, 22760.0, 22530.0, 22800.0, 22810.0, 23030.0,
  22230.0, 22330.0, 23240.0, 23510.0, 23760.0, 23560.0, 23680.0, 23740.0, 23620.0, 23760.0, 23610.0, 24040.0,
  24220.0, 25000.0, 23130.0, 21510.0, 17800.0, 8824.0, 243.1, 241.3, 239.5, 237.8, 236.3, 232.3, 228.1, 226.4,
  500.0, 500.0], [413.0, 3255.0, 5613.0, 6671.0, 8160.0, 9854.0, 11110.0, 11920.0, 13050.0, 11500.0, 12220.0,
  13770.0, 14230.0, 14980.0, 15960.0, 16880.0, 17590.0, 17680.0, 18090.0, 18660.0, 19200.0, 19510.0, 20040.0,
  20090.0, 20700.0, 20510.0, 20760.0, 20780.0, 20990.0, 20250.0, 20330.0, 21160.0, 21420.0, 21640.0, 21460.0,
  21580.0, 21630.0, 21520.0, 21660.0, 21510.0, 21910.0, 22140.0, 22990.0, 21370.0, 19930.0, 16520.0, 7865.0,
  236.4, 234.7, 232.9, 231.3, 229.9, 226.2, 222.2, 220.6, 500.0, 500.0], [263.4, 2758.0, 4890.0, 5841.0, 7147.0,
  8607.0, 9683.0, 10370.0, 11500.0, 9746.0, 10440.0, 12080.0, 12420.0, 13050.0, 13910.0, 14730.0, 15350.0,
  15430.0, 15810.0, 16310.0, 16810.0, 17100.0, 17580.0, 17630.0, 18200.0, 18050.0, 18280.0, 18310.0, 18500.0,
  17840.0, 17900.0, 18630.0, 18870.0, 19070.0, 18910.0, 19020.0, 19060.0, 18960.0, 19090.0, 18960.0, 19320.0,
  19590.0, 20510.0, 19190.0, 17960.0, 14920.0, 6688.0, 228.5, 226.9, 225.1, 223.6, 222.3, 218.9, 215.2, 213.5,
  500.0, 500.0], [216.9, 1573.0, 3161.0, 3867.0, 4815.0, 5857.0, 6609.0, 7070.0, 7888.0, 6452.0, 6849.0, 7976.0,
  8253.0, 8820.0, 9602.0, 10380.0, 11000.0, 11070.0, 11450.0, 11880.0, 12240.0, 12460.0, 12840.0, 12890.0,
  13320.0, 13210.0, 13400.0, 13420.0, 13570.0, 13070.0, 13120.0, 13670.0, 13860.0, 14010.0, 13880.0, 13970.0,
  14000.0, 13920.0, 14030.0, 13930.0, 14210.0, 14460.0, 15260.0, 14390.0, 13550.0, 11260.0, 4262.0, 216.3,
  214.7, 213.0, 211.5, 210.2, 206.8, 203.0, 201.5, 500.0, 500.0], [210.5, 846.9, 2018.0, 2538.0, 3227.0, 3995.0,
  4530.0, 4836.0, 5398.0, 4214.0, 4377.0, 5060.0, 5217.0, 5653.0, 6304.0, 6949.0, 7451.0, 7469.0, 7776.0,
  8185.0, 8567.0, 8794.0, 9145.0, 9181.0, 9523.0, 9444.0, 9594.0, 9603.0, 9722.0, 9327.0, 9366.0, 9792.0,
  9954.0, 10070.0, 9973.0, 10050.0, 10070.0, 10010.0, 10100.0, 10020.0, 10240.0, 10490.0, 11220.0, 10680.0,
  10120.0, 8276.0, 2411.0, 209.9, 208.2, 206.6, 205.0, 203.7, 200.3, 196.5, 195.1, 500.0, 500.0]],
 'pc': [0.03327, 0.1926, 0.6614, 0.9247, 1.085, 1.273, 1.52, 2.059, 5.6, 5.804, 6.299, 6.672, 6.906, 7.04, 7.249,
  7.366, 7.51, 7.563, 7.58, 7.608, 7.609, 7.618, 7.633, 7.608, 7.633, 7.592, 7.622, 7.616, 7.626, 7.595, 7.593,
  7.677, 7.662, 7.669, 7.678, 7.672, 7.673, 7.647, 7.666, 7.621, 7.261, 6.16, 4.996, 3.857, 2.96, 1.969, 1.312,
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
