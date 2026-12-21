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
 'hg': [2891.0, 2942.0, 3000.0, 3062.0, 3128.0, 3196.0, 3258.0, 3322.0, 3387.0, 3455.0, 3526.0, 3599.0, 3686.0,
  3808.0, 3935.0, 4068.0, 4207.0, 4353.0, 4452.0, 4546.0, 4639.0, 4729.0, 4817.0, 5029.0, 5309.0, 5585.0,
  5861.0, 6135.0, 6407.0, 6613.0, 6676.0, 6734.0, 6786.0, 6834.0, 6876.0, 6918.0, 6979.0, 7033.0, 7081.0,
  7122.0, 7156.0, 7183.0, 7203.0, 7216.0, 7221.0, 7219.0, 7219.0, 7219.0, 7211.0, 7198.0, 7179.0, 7047.0,
  6735.0, 6309.0, 6026.0, 6040.0, 6417.0, 6342.0, 6256.0, 5869.0, 5470.0, 5336.0, 5258.0, 5189.0, 5208.0,
  5227.0, 5153.0, 4760.0, 4370.0, 4204.0, 4246.0, 4284.0, 4318.0, 4224.0, 4130.0, 4039.0, 3952.0, 3869.0,
  3790.0, 3713.0, 3640.0, 3570.0, 3502.0, 3436.0, 3373.0, 3312.0, 3253.0, 3197.0, 3142.0, 3088.0, 3036.0,
  2984.0, 2933.0, 2884.0, 2837.0, 2794.0, 2752.0, 2712.0, 2673.0, 2634.0, 2597.0],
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
 'ss': [[14997.3, 339.577, 7.32369], [23331.2, 333.403, 7.35787], [22921.6, 329.615, 7.48808], [22334.8, 327.344,
  7.57473], [21839.1, 325.409, 7.64997], [18576.2, 322.946, 7.76985], [12656.0, 319.157, 7.89167], [8529.52,
  313.225, 7.95638]],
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
 'tb': [[293.15, 293.15, 293.15, 293.19, 293.71, 294.63, 295.65, 296.74, 298.08, 301.07, 305.0, 309.04, 312.82,
  316.19, 319.06, 321.54, 323.59, 325.5, 327.3, 329.98, 331.99, 333.58, 334.49, 335.43, 336.01, 336.43, 336.43,
  336.92, 337.21, 337.69, 338.17, 339.47, 339.77, 340.49, 340.91, 340.55, 340.81, 341.04, 340.63, 340.74,
  340.49, 338.84, 334.06, 328.24, 323.52, 320.05, 311.11, 301.4, 305.71, 310.09, 314.4, 318.67, 330.28, 343.48,
  352.04, 293.15, 293.15], [293.15, 293.15, 293.15, 293.2, 293.69, 294.52, 295.43, 296.38, 297.58, 300.3,
  303.66, 307.11, 310.3, 313.16, 315.58, 317.65, 319.4, 320.92, 322.49, 324.73, 326.5, 327.86, 328.68, 329.5,
  330.11, 330.55, 330.52, 331.0, 331.34, 331.64, 332.14, 333.39, 333.74, 334.51, 334.91, 334.57, 334.81, 335.01,
  334.66, 334.74, 334.54, 333.21, 329.13, 324.06, 319.91, 316.74, 307.43, 299.24, 303.79, 308.65, 313.38,
  317.87, 329.81, 342.95, 351.21, 293.15, 293.15], [293.15, 293.15, 293.15, 293.19, 293.59, 294.26, 295.02,
  295.81, 296.81, 298.98, 301.71, 304.64, 307.34, 309.82, 311.98, 313.85, 315.47, 316.83, 318.31, 320.44, 322.2,
  323.54, 324.4, 325.25, 325.95, 326.46, 326.49, 326.98, 327.36, 327.57, 328.05, 329.29, 329.71, 330.48, 330.84,
  330.56, 330.78, 330.95, 330.68, 330.72, 330.58, 329.57, 326.24, 321.87, 318.15, 315.17, 305.65, 298.82,
  303.41, 308.43, 313.31, 317.79, 329.59, 342.47, 350.51, 293.15, 293.15], [293.15, 293.15, 293.15, 293.18,
  293.51, 294.07, 294.71, 295.4, 296.26, 298.03, 300.32, 302.92, 305.28, 307.52, 309.52, 311.3, 312.84, 314.11,
  315.56, 317.63, 319.41, 320.76, 321.67, 322.54, 323.32, 323.88, 323.95, 324.44, 324.85, 325.01, 325.47,
  326.71, 327.17, 327.95, 328.29, 328.04, 328.25, 328.4, 328.18, 328.2, 328.11, 327.31, 324.5, 320.59, 317.16,
  314.3, 304.64, 298.67, 303.28, 308.38, 313.34, 317.77, 329.41, 342.1, 350.03, 293.15, 293.15], [293.15,
  293.15, 293.15, 293.17, 293.44, 293.91, 294.45, 295.04, 295.79, 297.24, 299.13, 301.48, 303.57, 305.63,
  307.51, 309.21, 310.72, 311.91, 313.34, 315.39, 317.18, 318.55, 319.51, 320.4, 321.24, 321.84, 321.93, 322.43,
  322.87, 322.98, 323.43, 324.67, 325.18, 325.95, 326.26, 326.06, 326.25, 326.39, 326.2, 326.21, 326.15, 325.53,
  323.15, 319.62, 316.41, 313.64, 303.89, 298.62, 303.28, 308.47, 313.52, 317.87, 329.37, 341.94, 349.87,
  293.15, 293.15], [293.15, 293.15, 293.15, 293.17, 293.36, 293.72, 294.15, 294.64, 295.26, 296.35, 297.79,
  299.83, 301.62, 303.46, 305.2, 306.82, 308.27, 309.38, 310.77, 312.79, 314.59, 315.98, 316.98, 317.91, 318.81,
  319.46, 319.59, 320.09, 320.56, 320.62, 321.05, 322.29, 322.84, 323.62, 323.9, 323.74, 323.91, 324.04, 323.9,
  323.89, 323.87, 323.45, 321.56, 318.46, 315.53, 312.85, 303.0, 298.56, 303.32, 308.62, 313.78, 318.09, 329.53,
  342.11, 350.14, 293.15, 293.15], [293.15, 293.15, 293.15, 293.16, 293.27, 293.51, 293.81, 294.17, 294.61,
  295.3, 296.21, 297.74, 299.06, 300.55, 302.04, 303.46, 304.77, 305.71, 307.0, 308.88, 310.61, 311.98, 313.02,
  313.95, 314.93, 315.62, 315.82, 316.33, 316.84, 316.83, 317.26, 318.5, 319.12, 319.89, 320.14, 320.03, 320.19,
  320.29, 320.22, 320.18, 320.22, 320.06, 318.81, 316.34, 313.82, 311.32, 301.43, 298.52, 303.93, 309.48,
  314.86, 319.66, 332.56, 347.11, 356.58, 293.15, 293.15], [293.15, 293.15, 293.15, 293.15, 293.2, 293.33,
  293.51, 293.73, 294.0, 294.32, 294.76, 295.74, 296.53, 297.53, 298.59, 299.66, 300.66, 301.28, 302.26, 303.71,
  305.14, 306.28, 307.24, 308.04, 309.03, 309.65, 309.9, 310.36, 310.89, 310.72, 311.13, 312.36, 313.01, 313.78,
  313.97, 313.94, 314.08, 314.14, 314.15, 314.07, 314.21, 314.34, 313.84, 312.06, 310.12, 307.77, 298.46,
  298.32, 304.32, 310.37, 316.25, 321.44, 335.44, 351.35, 361.82, 293.15, 293.15]],
 'hc': [[253.0, 1468.0, 2748.0, 3322.0, 4187.0, 5278.0, 6101.0, 6652.0, 7550.0, 6661.0, 7569.0, 8897.0, 9392.0,
  10080.0, 10930.0, 11690.0, 12280.0, 12450.0, 12790.0, 13300.0, 13710.0, 13920.0, 14290.0, 14320.0, 14730.0,
  14560.0, 14730.0, 14740.0, 14860.0, 14370.0, 14430.0, 15020.0, 15180.0, 15320.0, 15210.0, 15290.0, 15330.0,
  15260.0, 15340.0, 15250.0, 15510.0, 15570.0, 15940.0, 14650.0, 13520.0, 10940.0, 4869.0, 215.2, 214.0, 212.8,
  211.7, 210.6, 207.9, 204.9, 203.1, 500.0, 500.0], [547.0, 3506.0, 5979.0, 7089.0, 8666.0, 10470.0, 11810.0,
  12690.0, 13810.0, 12510.0, 13320.0, 14720.0, 15300.0, 16160.0, 17260.0, 18240.0, 19010.0, 19140.0, 19550.0,
  20160.0, 20720.0, 21010.0, 21560.0, 21580.0, 22220.0, 21970.0, 22240.0, 22240.0, 22440.0, 21680.0, 21770.0,
  22650.0, 22910.0, 23150.0, 22980.0, 23090.0, 23160.0, 23050.0, 23180.0, 23040.0, 23440.0, 23590.0, 24290.0,
  22450.0, 20880.0, 17270.0, 8691.0, 241.3, 239.9, 238.4, 237.0, 235.8, 232.7, 229.3, 227.3, 500.0, 500.0],
  [595.4, 3778.0, 6375.0, 7538.0, 9161.0, 10990.0, 12350.0, 13200.0, 14400.0, 12730.0, 13630.0, 14900.0,
  15410.0, 16210.0, 17280.0, 18220.0, 18970.0, 19080.0, 19480.0, 20070.0, 20660.0, 20950.0, 21500.0, 21540.0,
  22200.0, 21980.0, 22260.0, 22280.0, 22490.0, 21710.0, 21790.0, 22680.0, 22960.0, 23200.0, 23020.0, 23150.0,
  23210.0, 23100.0, 23240.0, 23090.0, 23510.0, 23740.0, 24630.0, 22910.0, 21380.0, 17740.0, 8773.0, 245.5,
  244.0, 242.5, 241.1, 239.8, 236.7, 233.3, 231.2, 500.0, 500.0], [549.9, 3647.0, 6184.0, 7319.0, 8881.0,
  10620.0, 11910.0, 12710.0, 13920.0, 12050.0, 12980.0, 14220.0, 14670.0, 15420.0, 16410.0, 17290.0, 17990.0,
  18080.0, 18460.0, 19010.0, 19590.0, 19870.0, 20410.0, 20450.0, 21100.0, 20910.0, 21190.0, 21210.0, 21420.0,
  20670.0, 20740.0, 21590.0, 21870.0, 22100.0, 21920.0, 22060.0, 22110.0, 22000.0, 22150.0, 22000.0, 22410.0,
  22680.0, 23650.0, 22100.0, 20690.0, 17190.0, 8281.0, 243.3, 241.9, 240.3, 238.9, 237.6, 234.5, 231.2, 229.2,
  500.0, 500.0], [413.0, 3255.0, 5613.0, 6666.0, 8100.0, 9687.0, 10850.0, 11560.0, 12720.0, 10820.0, 11580.0,
  12930.0, 13400.0, 14110.0, 15010.0, 15800.0, 16430.0, 16500.0, 16860.0, 17350.0, 17890.0, 18160.0, 18670.0,
  18710.0, 19320.0, 19150.0, 19410.0, 19440.0, 19640.0, 18940.0, 19010.0, 19790.0, 20050.0, 20270.0, 20100.0,
  20230.0, 20280.0, 20170.0, 20320.0, 20180.0, 20560.0, 20850.0, 21830.0, 20480.0, 19220.0, 15970.0, 7399.0,
  236.6, 235.2, 233.6, 232.2, 231.1, 228.1, 224.9, 222.9, 500.0, 500.0], [263.4, 2758.0, 4890.0, 5839.0, 7113.0,
  8511.0, 9516.0, 10130.0, 11220.0, 9316.0, 9864.0, 11310.0, 11790.0, 12460.0, 13240.0, 13940.0, 14500.0,
  14560.0, 14880.0, 15330.0, 15820.0, 16070.0, 16530.0, 16580.0, 17130.0, 17000.0, 17240.0, 17270.0, 17450.0,
  16820.0, 16880.0, 17580.0, 17820.0, 18010.0, 17860.0, 17990.0, 18020.0, 17930.0, 18070.0, 17940.0, 18290.0,
  18590.0, 19560.0, 18450.0, 17380.0, 14450.0, 6314.0, 228.6, 227.2, 225.7, 224.3, 223.2, 220.3, 217.3, 215.4,
  500.0, 500.0], [216.9, 1573.0, 3161.0, 3866.0, 4801.0, 5816.0, 6533.0, 6957.0, 7732.0, 6250.0, 6552.0, 7559.0,
  7855.0, 8401.0, 9124.0, 9788.0, 10330.0, 10380.0, 10720.0, 11180.0, 11650.0, 11850.0, 12200.0, 12240.0,
  12660.0, 12570.0, 12760.0, 12780.0, 12930.0, 12450.0, 12500.0, 13020.0, 13210.0, 13350.0, 13240.0, 13340.0,
  13360.0, 13290.0, 13400.0, 13300.0, 13570.0, 13830.0, 14650.0, 13910.0, 13150.0, 10960.0, 4044.0, 216.4,
  215.0, 213.5, 212.1, 210.9, 207.9, 204.6, 202.9, 500.0, 500.0], [210.5, 846.9, 2018.0, 2537.0, 3224.0, 3985.0,
  4508.0, 4801.0, 5344.0, 4150.0, 4290.0, 4930.0, 5044.0, 5429.0, 6025.0, 6598.0, 7066.0, 7064.0, 7329.0,
  7705.0, 8132.0, 8346.0, 8725.0, 8776.0, 9181.0, 9111.0, 9261.0, 9277.0, 9399.0, 9018.0, 9059.0, 9458.0,
  9614.0, 9727.0, 9632.0, 9718.0, 9737.0, 9676.0, 9772.0, 9691.0, 9909.0, 10150.0, 10890.0, 10410.0, 9893.0,
  8005.0, 2327.0, 210.0, 208.5, 206.9, 205.5, 204.3, 201.1, 197.6, 196.0, 500.0, 500.0]],
 'pc': [0.03328, 0.1927, 0.6615, 0.9248, 1.085, 1.272, 1.514, 2.042, 5.58, 5.777, 6.298, 6.672, 6.904, 7.037, 7.245,
  7.36, 7.502, 7.555, 7.57, 7.597, 7.596, 7.604, 7.617, 7.591, 7.615, 7.575, 7.604, 7.598, 7.608, 7.579, 7.576,
  7.658, 7.643, 7.649, 7.659, 7.653, 7.653, 7.628, 7.647, 7.602, 7.241, 6.139, 4.978, 3.846, 2.953, 1.965, 1.31,
  1.023, 0.9136, 0.7525, 0.6259, 0.5622, 0.3959, 0.1725, 0.07382, 0.0, 0.0],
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
 'ncyc': 5,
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
    return math.sqrt(2.0 / 3.0 * (d[0] ** 2 + d[1] ** 2 + d[2] ** 2 + 2 * (d[3] ** 2 + d[4] ** 2 + d[5] ** 2)))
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
