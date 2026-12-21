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
 'rh': [17.5378, 17.2744, 16.9858, 16.6971, 16.4084, 16.1198, 15.8311, 15.5424, 15.2537, 14.9651, 14.6764, 14.3877,
  14.099, 13.8104, 13.5217, 13.233, 12.9443, 12.6557, 12.3711, 12.0977, 11.8355, 11.5841, 11.3433, 11.1127,
  10.8922, 10.6815, 10.4805, 10.2889, 10.1065, 9.93331, 9.76902, 9.61355, 9.46675, 9.32852, 9.19873, 9.07729,
  8.9641, 8.85907, 8.76212, 8.6732, 8.59222, 8.51912, 8.45386, 8.39637, 8.34665, 8.30463, 8.27028, 8.24359,
  8.22455, 8.21313, 8.20931, 8.24943, 8.37302, 8.57492, 8.78542, 8.99426, 9.20146, 9.40698, 9.61085, 9.81309,
  10.0137, 10.2127, 10.41, 10.6057, 10.7998, 10.9922, 11.1831, 11.3723, 11.5599, 11.7459, 11.9303, 12.1131,
  12.2943, 12.4739, 12.6519, 12.8283, 13.0031, 13.1764, 13.348, 13.5181, 13.6867, 13.8536, 14.019, 14.1828,
  14.3451, 14.5058, 14.665, 14.8226, 14.9786, 15.1331, 15.2861, 15.4376, 15.5875, 15.7359, 15.8827, 16.0281,
  16.1718, 16.3141, 16.4549, 16.5942, 16.7319],
 'hh': [3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 2.9749, 2.8987, 2.8226, 2.7465, 2.6703, 2.5942, 2.5181, 2.4419, 2.3658, 2.2897,
  2.2135, 2.1374, 2.0613, 1.9851, 1.909, 1.8329, 1.7567, 1.6806, 1.6045, 1.5283, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5,
  1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5,
  1.5, 1.5, 1.5, 1.5329, 1.6091, 1.6852, 1.7613, 1.8375, 1.9136, 1.9897, 2.0659, 2.142, 2.2181, 2.2943, 2.3704,
  2.4465, 2.5227, 2.5988, 2.6749, 2.7511, 2.8272, 2.9033, 2.9795, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0,
  3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0, 3.0],
 'hg': [2892.0, 2944.0, 3005.0, 3067.0, 3133.0, 3199.0, 3259.0, 3322.0, 3387.0, 3454.0, 3525.0, 3598.0, 3685.0,
  3807.0, 3934.0, 4067.0, 4205.0, 4351.0, 4451.0, 4546.0, 4640.0, 4731.0, 4817.0, 5024.0, 5305.0, 5585.0,
  5861.0, 6135.0, 6406.0, 6610.0, 6674.0, 6734.0, 6788.0, 6836.0, 6877.0, 6919.0, 6980.0, 7034.0, 7082.0,
  7123.0, 7158.0, 7185.0, 7205.0, 7218.0, 7223.0, 7220.0, 7221.0, 7221.0, 7213.0, 7198.0, 7174.0, 7046.0,
  6736.0, 6327.0, 6074.0, 6107.0, 6501.0, 6435.0, 6356.0, 5975.0, 5584.0, 5465.0, 5406.0, 5353.0, 5387.0,
  5417.0, 5340.0, 4938.0, 4541.0, 4380.0, 4439.0, 4493.0, 4540.0, 4452.0, 4359.0, 4270.0, 4187.0, 4107.0,
  4030.0, 3956.0, 3884.0, 3816.0, 3750.0, 3686.0, 3625.0, 3565.0, 3507.0, 3452.0, 3398.0, 3346.0, 3295.0,
  3247.0, 3199.0, 3154.0, 3109.0, 3066.0, 3025.0, 2984.0, 2945.0, 2907.0, 2870.0],
 'pg': [5.8398, 5.836, 5.8314, 5.8265, 5.8211, 5.8152, 5.8087, 5.8015, 5.7937, 5.785, 5.7755, 5.7648, 5.753, 5.7399,
  5.7252, 5.7088, 5.6903, 5.6694, 5.6461, 5.6208, 5.5934, 5.5636, 5.5314, 5.4966, 5.4592, 5.4189, 5.3756,
  5.3292, 5.2795, 5.2265, 5.1701, 5.1101, 5.0465, 4.9792, 4.9082, 4.8334, 4.7549, 4.6726, 4.5867, 4.4971,
  4.4041, 4.3077, 4.2081, 4.1054, 4.0, 3.892, 3.7816, 3.6693, 3.5552, 3.4398, 3.323, 2.9411, 2.5561, 2.1951,
  1.9333, 1.7314, 1.5672, 1.4295, 1.3116, 1.2092, 1.1193, 1.0397, 0.96864, 0.90484, 0.84725, 0.79502, 0.74747,
  0.70402, 0.66419, 0.62755, 0.59376, 0.56253, 0.53359, 0.50671, 0.48169, 0.45837, 0.4366, 0.41622, 0.39713,
  0.37921, 0.36237, 0.34653, 0.33159, 0.31751, 0.3042, 0.29162, 0.27972, 0.26843, 0.25773, 0.24757, 0.23792,
  0.22874, 0.22, 0.21168, 0.20375, 0.19618, 0.18895, 0.18205, 0.17545, 0.16913, 0.16309],
 'T0': 2772.71138,
 'zed': [-25.0, -14.0, -7.0, -3.0, 0.0, 3.0, 7.0, 14.0, 25.0],
 'ss': [[16084.7, 341.588, 7.32419], [23934.6, 335.436, 7.36328], [23431.0, 331.665, 7.49544], [22844.0, 329.408,
  7.58207], [22233.9, 327.492, 7.65875], [18852.9, 325.114, 7.77562], [12990.7, 321.37, 7.89286], [10436.6,
  315.498, 7.94824]],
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
 'tb': [[293.15, 293.15, 293.15, 293.19, 293.73, 294.67, 295.73, 296.85, 298.24, 301.34, 305.41, 309.53, 313.45,
  317.0, 320.1, 322.69, 324.83, 326.82, 328.74, 331.58, 333.68, 335.39, 336.36, 337.39, 337.97, 338.41, 338.4,
  338.91, 339.2, 339.71, 340.19, 341.47, 341.74, 342.43, 342.85, 342.44, 342.68, 342.92, 342.47, 342.58, 342.3,
  340.56, 335.53, 329.53, 324.64, 321.22, 312.54, 301.53, 305.76, 310.03, 314.27, 318.54, 330.23, 343.58,
  352.28, 293.15, 293.15], [293.15, 293.15, 293.15, 293.19, 293.7, 294.54, 295.48, 296.46, 297.7, 300.49,
  303.96, 307.52, 310.87, 313.94, 316.63, 318.85, 320.71, 322.36, 324.05, 326.5, 328.37, 329.86, 330.74, 331.65,
  332.25, 332.7, 332.67, 333.16, 333.47, 333.82, 334.29, 335.5, 335.82, 336.54, 336.93, 336.54, 336.77, 336.96,
  336.58, 336.67, 336.44, 335.01, 330.69, 325.41, 321.07, 317.87, 308.66, 299.59, 303.92, 308.62, 313.23,
  317.55, 329.05, 341.74, 349.76, 293.15, 293.15], [293.15, 293.15, 293.15, 293.19, 293.62, 294.33, 295.14,
  295.99, 297.05, 299.39, 302.28, 305.39, 308.28, 310.98, 313.42, 315.45, 317.17, 318.64, 320.24, 322.55,
  324.39, 325.84, 326.75, 327.67, 328.36, 328.87, 328.88, 329.37, 329.73, 329.99, 330.45, 331.66, 332.04,
  332.77, 333.12, 332.79, 332.99, 333.17, 332.85, 332.9, 332.73, 331.58, 327.91, 323.26, 319.33, 316.3, 306.84,
  299.06, 303.58, 308.57, 313.39, 317.83, 329.54, 342.31, 350.29, 293.15, 293.15], [293.15, 293.15, 293.15,
  293.18, 293.54, 294.15, 294.84, 295.58, 296.51, 298.45, 300.92, 303.69, 306.26, 308.74, 311.03, 312.96,
  314.62, 316.01, 317.57, 319.84, 321.71, 323.17, 324.13, 325.08, 325.84, 326.41, 326.45, 326.95, 327.33,
  327.54, 327.98, 329.19, 329.61, 330.34, 330.67, 330.37, 330.56, 330.72, 330.45, 330.48, 330.35, 329.41,
  326.25, 322.05, 318.39, 315.48, 305.87, 298.9, 303.45, 308.53, 313.43, 317.83, 329.4, 341.98, 349.82, 293.15,
  293.15], [293.15, 293.15, 293.15, 293.18, 293.47, 293.98, 294.58, 295.23, 296.04, 297.65, 299.75, 302.24,
  304.55, 306.84, 309.0, 310.85, 312.46, 313.78, 315.32, 317.56, 319.44, 320.92, 321.92, 322.9, 323.72, 324.33,
  324.4, 324.9, 325.31, 325.47, 325.9, 327.11, 327.57, 328.3, 328.6, 328.34, 328.52, 328.66, 328.43, 328.45,
  328.35, 327.59, 324.86, 321.04, 317.61, 314.8, 305.07, 298.79, 303.41, 308.57, 313.53, 317.92, 329.49, 342.09,
  349.99, 293.15, 293.15], [293.15, 293.15, 293.15, 293.17, 293.39, 293.79, 294.28, 294.82, 295.5, 296.75,
  298.38, 300.58, 302.58, 304.66, 306.68, 308.45, 310.01, 311.25, 312.77, 314.97, 316.88, 318.37, 319.43,
  320.43, 321.32, 321.98, 322.09, 322.59, 323.03, 323.14, 323.56, 324.76, 325.27, 326.0, 326.28, 326.05, 326.21,
  326.35, 326.16, 326.15, 326.1, 325.55, 323.31, 319.92, 316.76, 314.04, 304.19, 298.74, 303.55, 308.76, 313.81,
  318.25, 330.05, 343.13, 351.46, 293.15, 293.15], [293.15, 293.15, 293.15, 293.16, 293.28, 293.55, 293.9,
  294.3, 294.81, 295.6, 296.65, 298.4, 299.95, 301.68, 303.44, 305.04, 306.49, 307.57, 309.0, 311.1, 312.96,
  314.44, 315.54, 316.56, 317.52, 318.23, 318.39, 318.9, 319.38, 319.41, 319.81, 321.02, 321.59, 322.32, 322.56,
  322.39, 322.54, 322.64, 322.52, 322.49, 322.5, 322.22, 320.65, 317.89, 315.13, 312.56, 302.63, 298.65, 303.85,
  309.23, 314.45, 319.1, 331.6, 345.71, 354.89, 293.15, 293.15], [293.15, 293.15, 293.15, 293.15, 293.22,
  293.37, 293.59, 293.85, 294.18, 294.59, 295.15, 296.32, 297.29, 298.48, 299.74, 300.99, 302.14, 302.9, 304.04,
  305.72, 307.31, 308.58, 309.61, 310.51, 311.5, 312.17, 312.39, 312.87, 313.38, 313.27, 313.66, 314.87, 315.49,
  316.22, 316.4, 316.31, 316.44, 316.5, 316.46, 316.39, 316.49, 316.52, 315.73, 313.69, 311.52, 309.14, 299.58,
  298.45, 304.26, 310.1, 315.79, 320.85, 334.54, 350.12, 360.36, 293.15, 293.15]],
 'hc': [[221.2, 1639.0, 3244.0, 3963.0, 5002.0, 6217.0, 7135.0, 7756.0, 8830.0, 7792.0, 8908.0, 10280.0, 10890.0,
  11610.0, 12490.0, 13280.0, 13890.0, 14050.0, 14410.0, 14920.0, 15380.0, 15640.0, 16060.0, 16100.0, 16560.0,
  16370.0, 16570.0, 16570.0, 16710.0, 16170.0, 16230.0, 16890.0, 17060.0, 17210.0, 17080.0, 17160.0, 17200.0,
  17130.0, 17210.0, 17110.0, 17400.0, 17450.0, 17830.0, 16360.0, 15100.0, 12470.0, 5996.0, 215.4, 214.2, 213.0,
  211.9, 210.9, 208.1, 205.1, 203.3, 500.0, 500.0], [448.0, 3235.0, 5587.0, 6642.0, 8142.0, 9861.0, 11150.0,
  11990.0, 13200.0, 11860.0, 12840.0, 14140.0, 14720.0, 15590.0, 16710.0, 17680.0, 18440.0, 18600.0, 19020.0,
  19650.0, 20220.0, 20530.0, 21080.0, 21120.0, 21740.0, 21490.0, 21750.0, 21760.0, 21940.0, 21210.0, 21290.0,
  22150.0, 22390.0, 22610.0, 22430.0, 22540.0, 22590.0, 22490.0, 22610.0, 22470.0, 22860.0, 22990.0, 23620.0,
  21800.0, 20240.0, 16740.0, 8486.0, 236.1, 234.8, 233.4, 232.1, 230.9, 227.9, 224.7, 222.8, 500.0, 500.0],
  [590.3, 3769.0, 6364.0, 7526.0, 9156.0, 11000.0, 12370.0, 13250.0, 14430.0, 12880.0, 13720.0, 15040.0,
  15590.0, 16440.0, 17590.0, 18570.0, 19360.0, 19490.0, 19930.0, 20570.0, 21170.0, 21490.0, 22080.0, 22130.0,
  22810.0, 22580.0, 22860.0, 22870.0, 23070.0, 22290.0, 22370.0, 23270.0, 23550.0, 23780.0, 23590.0, 23710.0,
  23770.0, 23650.0, 23790.0, 23640.0, 24060.0, 24260.0, 25080.0, 23270.0, 21690.0, 17970.0, 9074.0, 245.4,
  244.0, 242.5, 241.0, 239.8, 236.7, 233.3, 231.3, 500.0, 500.0], [590.3, 3768.0, 6362.0, 7522.0, 9126.0,
  10920.0, 12250.0, 13090.0, 14320.0, 12500.0, 13450.0, 14690.0, 15180.0, 15960.0, 17050.0, 18000.0, 18740.0,
  18860.0, 19290.0, 19900.0, 20510.0, 20830.0, 21410.0, 21470.0, 22150.0, 21950.0, 22230.0, 22250.0, 22450.0,
  21670.0, 21750.0, 22630.0, 22910.0, 23140.0, 22950.0, 23080.0, 23130.0, 23020.0, 23160.0, 23010.0, 23430.0,
  23670.0, 24600.0, 22930.0, 21420.0, 17790.0, 8818.0, 245.4, 244.0, 242.5, 241.0, 239.8, 236.7, 233.4, 231.4,
  500.0, 500.0], [542.5, 3514.0, 5991.0, 7097.0, 8611.0, 10290.0, 11530.0, 12300.0, 13510.0, 11590.0, 12520.0,
  13710.0, 14160.0, 14910.0, 15970.0, 16850.0, 17540.0, 17640.0, 18040.0, 18610.0, 19200.0, 19510.0, 20060.0,
  20120.0, 20780.0, 20610.0, 20880.0, 20890.0, 21090.0, 20350.0, 20420.0, 21250.0, 21530.0, 21740.0, 21560.0,
  21690.0, 21730.0, 21620.0, 21760.0, 21620.0, 22020.0, 22290.0, 23260.0, 21760.0, 20370.0, 16940.0, 8164.0,
  241.5, 240.1, 238.5, 237.1, 235.9, 232.8, 229.6, 227.6, 500.0, 500.0], [380.3, 2650.0, 4732.0, 5660.0, 6916.0,
  8303.0, 9310.0, 9931.0, 10960.0, 9221.0, 9869.0, 11040.0, 11470.0, 12230.0, 13320.0, 14050.0, 14620.0,
  14700.0, 15040.0, 15510.0, 16010.0, 16270.0, 16750.0, 16810.0, 17370.0, 17230.0, 17470.0, 17480.0, 17660.0,
  17030.0, 17090.0, 17780.0, 18020.0, 18200.0, 18050.0, 18160.0, 18200.0, 18100.0, 18230.0, 18100.0, 18450.0,
  18710.0, 19610.0, 18420.0, 17290.0, 14390.0, 6428.0, 228.0, 226.6, 225.1, 223.8, 222.6, 219.7, 216.5, 214.6,
  500.0, 500.0], [222.0, 1578.0, 3170.0, 3877.0, 4816.0, 5840.0, 6567.0, 7003.0, 7794.0, 6318.0, 6643.0, 7681.0,
  8030.0, 8725.0, 9734.0, 10340.0, 10830.0, 10880.0, 11180.0, 11590.0, 12010.0, 12230.0, 12590.0, 12640.0,
  13080.0, 12990.0, 13180.0, 13200.0, 13340.0, 12850.0, 12900.0, 13430.0, 13620.0, 13760.0, 13640.0, 13730.0,
  13750.0, 13680.0, 13790.0, 13680.0, 13960.0, 14210.0, 15000.0, 14210.0, 13400.0, 11160.0, 4243.0, 213.8,
  212.4, 211.0, 209.6, 208.5, 205.6, 202.4, 200.7, 500.0, 500.0], [210.6, 933.6, 2225.0, 2798.0, 3549.0, 4357.0,
  4917.0, 5237.0, 5825.0, 4580.0, 4747.0, 5458.0, 5615.0, 6069.0, 6749.0, 7381.0, 7895.0, 7920.0, 8233.0,
  8670.0, 9118.0, 9319.0, 9682.0, 9735.0, 10110.0, 10030.0, 10190.0, 10210.0, 10330.0, 9933.0, 9966.0, 10380.0,
  10540.0, 10650.0, 10550.0, 10630.0, 10650.0, 10580.0, 10680.0, 10600.0, 10820.0, 11060.0, 11780.0, 11260.0,
  10690.0, 8787.0, 2691.0, 210.2, 208.6, 207.1, 205.7, 204.6, 201.5, 198.0, 196.4, 500.0, 500.0]],
 'pc': [0.03319, 0.1914, 0.662, 0.9267, 1.087, 1.274, 1.516, 2.045, 5.583, 5.78, 6.3, 6.672, 6.905, 7.038, 7.246,
  7.361, 7.503, 7.556, 7.572, 7.598, 7.598, 7.606, 7.619, 7.594, 7.618, 7.578, 7.607, 7.601, 7.611, 7.581,
  7.578, 7.66, 7.646, 7.652, 7.661, 7.655, 7.656, 7.63, 7.649, 7.605, 7.243, 6.142, 4.981, 3.848, 2.955, 1.966,
  1.311, 1.023, 0.9136, 0.7525, 0.6259, 0.5623, 0.3959, 0.1725, 0.07383, 0.0, 0.0],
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
