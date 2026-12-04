(() => {
  const desk = document.querySelector('#data-desk');
  if (!desk) return;
  const data = {"planets":{"kepler-1869-b":{"name":"Kepler-1869 b","host":"Kepler-1869","days":8.167360306,"eccentricity":null,"bibcode":"2022ApJ...926..120V","reference":"Valizadegan et al. 2022"},"trappist-1-e":{"name":"TRAPPIST-1 e","host":"TRAPPIST-1","days":6.101013,"eccentricity":null,"bibcode":"2021PSJ.....2....1A","reference":"Agol et al. 2021"},"kepler-452-b":{"name":"Kepler-452 b","host":"Kepler-452","days":384.843,"eccentricity":null,"bibcode":"2015AJ....150...56J","reference":"Jenkins et al. 2015"},"hd-181433-c":{"name":"HD 181433 c","host":"HD 181433","days":1018.5,"eccentricity":0.2402,"bibcode":"2026MNRAS.547ag370S","reference":"Standing et al. 2026"}},"months":["2025-11","2025-12","2026-01","2026-02","2026-03","2026-04","2026-05","2026-06","2026-07","2026-08","2026-09","2026-10"],"products":{"eggs":{"name":"Eggs, 1 dozen","bc":[5.5,5.49,5.53,5.54,5.49,5.58,5.69,5.63,5.75,5.71,5.71,5.78],"ns":[5.31,5.25,5.33,5.35,5.3,5.35,5.39,5.39,5.42,5.3,5.34,5.47],"productId":"v1353834290","vectors":["v1159447354","v1159447074"]},"v1458869905":{"name":"Almonds, 200 grams","bc":[5.12,5.33,5.26,5.61,5.33,5.57,5.42,5.45,5.54,5.47,5.38,5.54],"ns":[5.13,5.46,5.55,5.71,5.51,5.72,5.55,5.71,5.78,5.69,5.53,5.72],"productId":"v1458869905","vectors":["v1458870235","v1458870004"]},"v1353834331":{"name":"Apple juice, 2 litres","bc":[4.43,4.44,4.41,4.61,4.51,4.51,4.69,4.57,4.57,4.46,4.34,4.51],"ns":[4.12,4.09,4.26,4.36,4.42,4.32,4.39,4.47,4.46,4.19,4.12,4.27],"productId":"v1353834331","vectors":["v1353834700","v1353834441"]},"v1353834291":{"name":"Apples, per kilogram","bc":[4.96,5.38,5.56,6.05,5.85,6.33,6.62,6.71,6.87,6.68,5.01,4.42],"ns":[5.54,5.45,6.1,6.31,6.07,6.37,6.86,7.0,7.33,7.24,6.19,5.4],"productId":"v1353834291","vectors":["v1159447355","v1159447075"]},"v1353834299":{"name":"Avocado, unit","bc":[2.21,2.33,2.45,2.21,2.46,2.23,2.23,2.44,2.45,2.56,2.3,2.38],"ns":[2.05,1.92,2.19,1.93,2.22,2.11,2.12,2.19,2.28,2.33,1.78,1.82],"productId":"v1353834299","vectors":["v1159447363","v1159447083"]},"v1353834337":{"name":"Baby food, 128 millilitres","bc":[1.52,1.49,1.48,1.47,1.49,1.45,1.48,1.48,1.45,1.5,1.47,1.49],"ns":[1.55,1.52,1.52,1.52,1.55,1.51,1.54,1.53,1.54,1.55,1.49,1.46],"productId":"v1353834337","vectors":["v1353834706","v1353834447"]},"v1353834280":{"name":"Bacon, 500 grams","bc":[8.58,8.29,8.1,7.89,7.72,7.23,8.08,7.02,7.1,6.18,7.14,6.96],"ns":[7.47,7.79,7.59,7.52,7.65,7.07,7.63,6.84,7.17,6.59,6.76,6.7],"productId":"v1353834280","vectors":["v1159447344","v1159447064"]},"bananas":{"name":"Bananas, per kilogram","bc":[1.63,1.61,1.67,1.8,1.83,1.84,1.85,1.85,1.83,1.84,1.83,1.84],"ns":[1.97,1.94,2.02,2.15,2.16,2.18,2.17,2.16,2.15,2.16,2.17,2.17],"productId":"v1353834294","vectors":["v1159447358","v1159447078"]},"v1353834311":{"name":"Beef rib cuts, per kilogram","bc":[42.69,34.28,39.08,33.44,43.08,33.7,30.97,37.64,36.37,39.42,34.15,31.85],"ns":[31.43,25.49,36.44,43.53,41.43,26.33,32.66,32.26,39.51,45.88,45.08,27.73],"productId":"v1353834311","vectors":["v1353834680","v1353834421"]},"v1353834271":{"name":"Beef stewing cuts, per kilogram","bc":[23.68,25.63,22.99,25.02,24.19,24.88,24.94,25.81,26.83,24.43,26.63,25.12],"ns":[23.32,27.07,21.59,25.54,21.54,22.91,23.97,24.52,25.47,22.14,28.15,23.62],"productId":"v1353834271","vectors":["v1159447335","v1159447055"]},"v1353834272":{"name":"Beef striploin cuts, per kilogram","bc":[45.94,36.46,45.12,41.66,43.69,45.4,40.88,43.52,43.02,48.53,44.23,33.28],"ns":[43.66,32.24,40.28,32.82,40.75,46.54,36.9,40.95,34.55,40.75,33.58,29.66],"productId":"v1353834272","vectors":["v1159447336","v1159447056"]},"v1353834273":{"name":"Beef top sirloin cuts, per kilogram","bc":[34.14,31.81,33.28,28.69,32.34,29.43,32.94,29.95,32.84,27.9,33.4,26.38],"ns":[30.13,30.95,30.33,33.28,28.09,28.51,22.49,33.6,31.72,26.77,30.31,27.91],"productId":"v1353834273","vectors":["v1159447337","v1159447057"]},"v1353834288":{"name":"Block cheese, 500 grams","bc":[7.26,7.12,7.46,7.33,7.33,7.18,7.3,7.32,7.39,7.44,7.29,7.41],"ns":[6.85,6.79,7.2,7.07,7.0,6.92,7.03,7.1,7.15,7.18,6.99,7.04],"productId":"v1353834288","vectors":["v1159447352","v1159447072"]},"v1353834309":{"name":"Broccoli, unit","bc":[4.16,4.48,4.98,4.8,3.95,3.75,3.92,3.58,3.57,3.71,3.71,3.73],"ns":[3.16,2.98,3.28,3.36,3.21,3.2,4.06,3.67,3.15,3.06,2.95,2.72],"productId":"v1353834309","vectors":["v1159447373","v1159447093"]},"v1458869906":{"name":"Brown rice, 900 grams ","bc":[6.26,6.36,6.38,6.22,5.58,6.09,6.02,6.02,6.27,6.11,6.01,6.03],"ns":[6.04,6.16,6.09,6.2,5.64,6.08,6.24,6.15,6.34,6.25,6.33,6.2],"productId":"v1458869906","vectors":["v1458870236","v1458870005"]},"butter":{"name":"Butter, 454 grams","bc":[5.85,5.83,6.34,5.96,5.62,6.34,5.8,6.13,6.12,5.84,5.74,5.82],"ns":[5.61,5.85,5.99,5.84,5.55,6.28,5.67,6.13,6.0,5.61,5.62,5.82],"productId":"v1353834287","vectors":["v1159447351","v1159447071"]},"v1353834302":{"name":"Cabbage, per kilogram","bc":[2.82,2.77,2.69,2.83,2.85,3.05,3.31,3.04,3.14,2.93,2.33,2.54],"ns":[2.73,2.64,2.55,2.44,2.56,2.84,2.88,2.76,2.83,2.65,2.52,2.42],"productId":"v1353834302","vectors":["v1159447366","v1159447086"]},"v1353834340":{"name":"Canned baked beans, 398 millilitres","bc":[1.79,1.87,1.91,1.78,1.84,1.98,1.95,1.95,1.84,1.85,1.82,1.96],"ns":[1.83,2.09,2.04,1.82,1.91,2.03,1.98,1.92,1.87,1.98,1.84,1.97],"productId":"v1353834340","vectors":["v1353834709","v1353834450"]},"v1353834343":{"name":"Canned beans and lentils, 540 millilitres","bc":[1.72,1.72,1.72,1.74,1.71,1.63,1.68,1.73,1.72,1.74,1.74,1.8],"ns":[1.85,1.87,1.82,1.89,1.89,1.64,1.76,1.83,1.89,1.89,1.92,1.93],"productId":"v1353834343","vectors":["v1353834712","v1353834453"]},"v1458869907":{"name":"Canned corn, 341 millilitres","bc":[1.77,1.73,1.76,1.77,1.63,1.68,1.58,1.67,1.58,1.69,1.72,1.59],"ns":[1.78,1.69,1.69,1.76,1.62,1.66,1.62,1.73,1.66,1.76,1.74,1.66],"productId":"v1458869907","vectors":["v1458870237","v1458870006"]},"v1458869908":{"name":"Canned peach, 398 millilitres","bc":[2.51,2.48,2.58,2.63,2.6,2.51,2.54,2.55,2.49,2.51,2.48,2.5],"ns":[2.45,2.52,2.7,2.79,2.58,2.55,2.61,2.58,2.58,2.55,2.46,2.57],"productId":"v1458869908","vectors":["v1458870238","v1458870007"]},"v1458869909":{"name":"Canned pear, 398 millilitres","bc":[2.93,2.93,3.03,3.02,2.96,2.73,2.92,2.99,2.83,2.92,2.82,2.82],"ns":[2.79,2.81,3.04,3.1,3.0,2.87,2.94,3.12,2.93,2.98,2.78,2.89],"productId":"v1458869909","vectors":["v1458870239","v1458870008"]},"v1353834314":{"name":"Canned salmon, 213 grams","bc":[4.86,5.26,5.53,5.29,5.62,5.82,5.81,5.87,5.41,6.05,6.06,6.18],"ns":[4.65,4.66,5.08,4.8,5.06,5.44,5.58,5.49,5.3,5.64,5.76,6.08],"productId":"v1353834314","vectors":["v1353834683","v1353834424"]},"v1353834342":{"name":"Canned soup, 284 millilitres","bc":[1.44,1.64,1.43,1.56,1.47,1.44,1.56,1.45,1.66,1.5,1.46,1.57],"ns":[1.35,1.66,1.33,1.5,1.48,1.43,1.68,1.48,1.7,1.41,1.36,1.49],"productId":"v1353834342","vectors":["v1353834711","v1353834452"]},"v1353834341":{"name":"Canned tomatoes, 796 millilitres","bc":[2.34,2.3,2.2,2.25,2.33,2.22,2.3,2.43,2.35,2.24,2.16,2.3],"ns":[2.28,2.44,2.22,2.37,2.42,2.18,2.43,2.42,2.42,2.37,2.28,2.3],"productId":"v1353834341","vectors":["v1353834710","v1353834451"]},"v1353834282":{"name":"Canned tuna, 170 grams","bc":[1.75,1.64,1.75,1.71,1.67,1.66,1.67,1.7,1.89,1.78,1.71,1.69],"ns":[1.94,1.79,1.96,1.88,1.73,1.7,1.79,1.87,2.05,1.89,1.84,1.82],"productId":"v1353834282","vectors":["v1159447346","v1159447066"]},"v1458869910":{"name":"Canola oil, 3 litres","bc":[11.01,10.94,10.28,10.48,10.83,10.29,9.75,10.94,11.16,11.11,11.44,11.89],"ns":[13.0,13.35,12.85,12.2,12.71,12.35,11.39,12.12,12.72,13.24,13.09,13.91],"productId":"v1458869910","vectors":["v1458870240","v1458870009"]},"v1353834298":{"name":"Cantaloupe, unit","bc":[4.16,4.75,4.75,4.35,4.16,4.3,4.22,4.63,5.61,3.36,3.57,4.35],"ns":[4.73,4.83,5.05,4.18,4.29,4.43,4.31,4.79,5.52,3.69,3.98,4.06],"productId":"v1353834298","vectors":["v1159447362","v1159447082"]},"v1353834303":{"name":"Carrots, 1.36 kilograms","bc":[4.23,4.57,4.48,4.77,4.62,4.99,4.92,5.07,5.2,4.85,4.18,4.31],"ns":[2.83,3.31,3.52,3.64,3.86,4.13,5.01,5.19,4.88,3.96,3.26,3.56],"productId":"v1353834303","vectors":["v1159447367","v1159447087"]},"v1353834306":{"name":"Celery, unit","bc":[3.32,3.86,4.35,4.49,4.19,3.75,4.19,4.04,3.69,3.29,2.83,3.14],"ns":[3.49,4.16,4.42,4.51,4.31,3.77,4.17,4.33,4.01,3.57,3.06,3.32],"productId":"v1353834306","vectors":["v1159447370","v1159447090"]},"v1353834328":{"name":"Cereal, 400 grams","bc":[4.2,4.25,4.15,4.22,4.13,4.14,4.1,4.13,4.15,4.18,4.11,4.24],"ns":[4.25,4.45,4.24,4.33,4.21,4.28,4.15,4.23,4.24,4.27,4.18,4.36],"productId":"v1353834328","vectors":["v1353834697","v1353834438"]},"v1353834278":{"name":"Chicken breasts, per kilogram","bc":[17.65,17.97,18.55,18.19,18.44,18.65,17.72,17.34,17.3,16.65,17.69,17.41],"ns":[15.78,16.88,15.96,16.13,18.56,15.35,15.23,14.76,14.55,14.58,14.82,14.39],"productId":"v1353834278","vectors":["v1159447342","v1159447062"]},"v1353834313":{"name":"Chicken drumsticks, per kilogram","bc":[7.9,8.05,7.8,7.52,7.27,7.35,8.62,7.17,7.19,9.44,8.18,8.73],"ns":[7.39,8.49,7.73,8.08,7.46,7.27,8.14,8.58,8.3,7.69,7.73,7.08],"productId":"v1353834313","vectors":["v1353834682","v1353834423"]},"v1353834279":{"name":"Chicken thigh, per kilogram","bc":[12.98,13.33,13.06,13.7,13.16,14.05,13.66,13.4,13.73,13.95,13.75,14.03],"ns":[9.07,11.16,10.33,11.0,10.66,10.32,12.69,12.11,13.36,12.44,12.64,12.21],"productId":"v1353834279","vectors":["v1159447343","v1159447063"]},"v1458869911":{"name":"Cookies and sweet biscuits, 300 grams ","bc":[3.62,3.41,3.5,3.49,3.38,3.47,3.39,3.48,3.4,3.48,3.5,3.63],"ns":[3.84,3.7,3.63,3.69,3.57,3.6,3.63,3.39,3.58,3.63,3.61,3.64],"productId":"v1458869911","vectors":["v1458870241","v1458870010"]},"v1458869912":{"name":"Crackers and crisp breads, 200 grams ","bc":[3.09,2.82,3.19,2.87,2.74,2.73,2.96,2.88,2.66,2.56,2.72,2.73],"ns":[3.21,3.04,3.33,3.1,2.88,2.9,3.25,3.2,2.76,2.66,2.86,3.02],"productId":"v1458869912","vectors":["v1458870242","v1458870011"]},"v1353834286":{"name":"Cream, 1 litre","bc":[4.71,4.63,4.8,4.86,4.63,4.73,4.83,4.89,4.87,4.91,4.79,4.9],"ns":[5.43,5.31,5.31,5.37,5.41,5.46,5.43,5.57,5.55,5.57,5.51,5.55],"productId":"v1353834286","vectors":["v1159447350","v1159447070"]},"v1353834307":{"name":"Cucumber, unit","bc":[1.86,1.79,2.06,2.27,2.06,1.63,1.52,1.4,1.71,1.6,1.63,1.85],"ns":[1.8,1.92,2.03,2.13,2.2,1.72,1.76,1.55,1.76,1.66,1.71,1.72],"productId":"v1353834307","vectors":["v1159447371","v1159447091"]},"v1353834345":{"name":"Deodorant, 85 grams","bc":[8.85,8.52,8.29,8.59,8.6,8.59,8.6,8.55,8.63,8.64,8.7,8.23],"ns":[8.43,8.11,8.1,8.18,8.19,8.28,8.31,8.17,8.42,8.48,8.41,7.77],"productId":"v1353834345","vectors":["v1353834714","v1353834455"]},"v1353834344":{"name":"Dried lentils, 900 grams","bc":[3.72,3.75,3.9,3.89,3.78,3.85,3.7,3.79,3.78,3.81,3.63,3.71],"ns":[3.79,3.85,4.08,4.13,4.01,4.08,3.96,3.96,4.08,4.05,3.93,3.98],"productId":"v1353834344","vectors":["v1353834713","v1353834454"]},"v1458869913":{"name":"Dry beans and legumes, 900 grams ","bc":[3.45,3.45,3.54,3.56,3.46,3.53,3.48,3.44,3.47,3.47,3.45,3.48],"ns":[3.62,3.69,3.87,3.81,3.63,3.83,3.72,3.64,3.72,3.71,3.73,3.75],"productId":"v1458869913","vectors":["v1458870243","v1458870012"]},"v1353834327":{"name":"Dry or fresh pasta, 500 grams","bc":[3.71,3.66,3.46,3.81,3.82,3.72,3.78,3.64,3.76,3.65,3.63,3.76],"ns":[3.56,3.41,3.36,3.79,3.6,3.74,3.69,3.69,3.74,3.71,3.71,3.81],"productId":"v1353834327","vectors":["v1353834696","v1353834437"]},"v1458869914":{"name":"Flatbread and pita, 500 grams ","bc":[3.28,3.33,3.35,3.53,2.89,3.28,3.58,3.55,3.58,3.63,3.46,3.3],"ns":[4.19,4.25,3.91,3.99,3.59,3.79,4.12,4.11,4.26,4.26,4.16,4.13],"productId":"v1458869914","vectors":["v1458870244","v1458870013"]},"v1353834322":{"name":"Frozen broccoli, 500 grams","bc":[3.83,3.5,3.79,4.04,3.61,3.63,4.16,4.14,4.17,4.04,3.96,3.86],"ns":[3.87,3.66,4.19,4.24,3.67,3.73,4.35,4.23,4.26,4.01,4.01,4.09],"productId":"v1353834322","vectors":["v1353834691","v1353834432"]},"v1353834323":{"name":"Frozen corn, 750 grams ","bc":[3.82,3.46,3.78,3.85,3.43,3.42,3.88,3.99,3.98,3.91,3.74,3.74],"ns":[3.89,3.58,3.84,3.6,3.3,3.45,3.82,3.87,3.83,3.71,3.71,3.6],"productId":"v1353834323","vectors":["v1353834692","v1353834433"]},"v1353834320":{"name":"Frozen french fried potatoes, 750 grams","bc":[3.6,3.58,3.44,2.77,3.32,3.39,3.41,3.36,3.43,3.48,3.3,3.28],"ns":[3.66,3.55,3.47,2.78,3.59,3.53,3.57,3.46,3.61,3.59,3.35,3.4],"productId":"v1353834320","vectors":["v1353834689","v1353834430"]},"v1353834321":{"name":"Frozen green beans, 750 grams","bc":[4.07,3.87,4.1,4.22,4.12,4.07,4.4,4.52,4.38,4.48,4.4,4.29],"ns":[4.78,4.5,4.66,4.47,4.23,4.34,4.59,4.7,4.46,4.45,4.44,4.36],"productId":"v1353834321","vectors":["v1353834690","v1353834431"]},"v1353834324":{"name":"Frozen mixed vegetables, 750 grams ","bc":[3.79,3.54,3.79,3.99,3.91,3.87,4.07,4.1,4.12,4.2,4.08,4.0],"ns":[4.36,4.1,4.21,4.04,3.84,3.92,4.19,4.25,4.17,4.2,4.17,4.02],"productId":"v1353834324","vectors":["v1353834693","v1353834434"]},"v1353834325":{"name":"Frozen peas, 750 grams","bc":[3.72,3.43,3.69,3.75,3.42,3.38,3.79,3.86,3.82,3.8,3.67,3.69],"ns":[3.83,3.62,3.82,3.71,3.41,3.46,3.79,3.77,3.75,3.68,3.68,3.61],"productId":"v1353834325","vectors":["v1353834694","v1353834435"]},"v1458869915":{"name":"Frozen pizza, 390 grams","bc":[4.75,4.75,4.81,4.43,4.77,4.51,4.82,4.78,4.79,4.98,4.72,4.56],"ns":[4.97,4.77,4.78,4.27,5.01,4.53,4.88,4.71,4.98,4.82,4.92,4.6],"productId":"v1458869915","vectors":["v1458870245","v1458870014"]},"v1458869916":{"name":"Frozen spinach, 300 grams","bc":[1.87,1.92,1.98,2.04,2.08,1.99,1.97,2.02,2.02,2.13,2.03,2.0],"ns":[1.91,1.99,2.03,2.13,2.02,1.9,2.03,2.06,2.12,2.11,2.11,2.09],"productId":"v1458869916","vectors":["v1458870246","v1458870015"]},"v1458869917":{"name":"Frozen strawberries, 600 grams","bc":[5.57,5.59,5.66,5.56,4.98,5.49,5.57,5.71,5.5,5.64,5.47,5.34],"ns":[5.55,5.49,5.85,5.67,4.91,5.23,5.62,5.55,5.37,5.29,5.16,5.4],"productId":"v1458869917","vectors":["v1458870247","v1458870016"]},"v1353834297":{"name":"Grapes, per kilogram","bc":[7.19,8.34,8.91,8.78,8.53,8.87,11.29,9.02,8.81,7.82,8.04,7.81],"ns":[8.03,8.82,9.14,8.34,8.74,8.46,11.19,9.78,8.36,8.1,8.43,7.84],"productId":"v1353834297","vectors":["v1159447361","v1159447081"]},"v1353834274":{"name":"Ground beef, per kilogram","bc":[17.38,16.66,16.82,17.2,16.98,17.81,17.41,18.39,17.81,18.53,18.04,18.5],"ns":[15.8,15.31,14.89,15.38,14.96,15.88,16.95,16.63,16.68,16.25,16.23,16.42],"productId":"v1353834274","vectors":["v1159447338","v1159447058"]},"v1458869918":{"name":"Hummus, 227 grams","bc":[3.73,3.71,3.88,3.73,3.93,3.8,3.73,3.82,3.89,3.91,3.75,3.8],"ns":[3.78,3.84,3.92,3.89,4.02,3.87,3.92,3.94,3.96,3.99,3.87,3.87],"productId":"v1458869918","vectors":["v1458870248","v1458870017"]},"v1353834318":{"name":"Iceberg lettuce, unit","bc":[4.07,3.78,3.63,3.92,3.68,3.62,4.33,3.7,3.39,3.13,3.31,3.88],"ns":[3.96,3.94,3.86,3.97,3.9,4.12,4.6,4.06,3.54,3.14,3.24,3.8],"productId":"v1353834318","vectors":["v1353834687","v1353834428"]},"v1458869919":{"name":"Infant formula, 900 grams ","bc":[51.47,51.57,51.3,50.08,50.16,50.01,50.82,50.32,50.53,49.67,50.38,50.07],"ns":[51.19,50.5,51.57,51.03,49.9,49.87,50.47,50.15,49.88,49.81,49.47,49.55],"productId":"v1458869919","vectors":["v1458870249","v1458870018"]},"v1353834335":{"name":"Ketchup, 1 litre","bc":[4.81,4.85,4.8,4.73,4.85,4.61,4.76,4.53,4.28,4.46,4.75,5.0],"ns":[4.97,5.0,5.12,5.13,4.96,4.89,4.96,4.73,4.63,4.67,4.97,5.28],"productId":"v1353834335","vectors":["v1353834704","v1353834445"]},"v1458869920":{"name":"Laundry detergent, 4.43 litres","bc":[12.66,13.01,12.4,13.25,12.38,14.02,13.7,13.29,12.93,13.45,14.64,15.65],"ns":[13.28,13.2,12.88,14.05,12.63,14.7,14.19,14.14,12.99,13.82,15.1,16.26],"productId":"v1458869920","vectors":["v1458870250","v1458870019"]},"v1353834296":{"name":"Lemons, unit","bc":[1.04,1.03,1.05,1.03,1.07,1.07,1.11,1.12,1.16,1.17,1.1,1.13],"ns":[0.92,1.02,1.06,1.12,1.23,1.29,1.27,1.34,1.27,1.04,1.11,1.16],"productId":"v1353834296","vectors":["v1159447360","v1159447080"]},"v1353834315":{"name":"Limes, unit","bc":[0.82,0.75,0.8,0.77,0.86,0.94,1.09,1.22,1.14,0.97,0.89,0.97],"ns":[0.86,0.89,0.9,0.88,0.87,0.98,1.07,1.11,1.17,0.99,0.93,0.95],"productId":"v1353834315","vectors":["v1353834684","v1353834425"]},"v1458869921":{"name":"Margarine, 907 grams","bc":[7.38,7.68,7.5,7.41,7.48,7.49,6.83,6.21,6.13,5.9,5.74,5.81],"ns":[7.61,7.85,7.64,7.83,7.87,7.81,7.13,6.52,6.49,6.38,6.39,6.26],"productId":"v1458869921","vectors":["v1458870251","v1458870020"]},"v1353834339":{"name":"Mayonnaise, 890 millilitres ","bc":[6.32,6.4,6.45,6.51,6.48,6.46,6.0,6.32,6.38,6.5,6.84,6.95],"ns":[6.22,6.19,6.25,6.4,6.17,5.88,5.23,6.37,6.27,6.29,6.69,6.71],"productId":"v1353834339","vectors":["v1353834708","v1353834449"]},"v1458869922":{"name":"Meatless burgers, 226 grams","bc":[7.43,7.46,7.6,7.86,7.62,7.43,7.39,7.49,7.41,7.61,7.65,7.56],"ns":[7.2,7.45,7.4,7.71,7.36,7.45,7.5,7.47,7.49,7.36,7.03,6.92],"productId":"v1458869922","vectors":["v1458870252","v1458870021"]},"v1353834283":{"name":"Milk, 1 litre","bc":[3.06,3.09,3.11,3.18,3.2,3.18,3.17,3.18,3.18,3.19,3.19,3.2],"ns":[3.15,3.12,3.15,3.25,3.24,3.24,3.25,3.24,3.26,3.26,3.24,3.22],"productId":"v1353834283","vectors":["v1159447347","v1159447067"]},"milk-2-litres":{"name":"Milk, 2 litres","bc":[5.51,5.48,5.51,5.59,5.66,5.58,5.64,5.64,5.67,5.62,5.63,5.67],"ns":[4.95,4.94,4.95,5.01,5.05,5.0,5.02,5.0,5.04,5.04,5.06,5.07],"productId":"v1353834284","vectors":["v1159447348","v1159447068"]},"v1353834285":{"name":"Milk, 4 litres","bc":[6.1,6.08,6.1,6.23,6.21,6.23,6.27,6.25,6.23,6.23,6.23,6.28],"ns":[7.23,7.23,7.26,7.36,7.35,7.33,7.26,7.24,7.27,7.26,7.23,7.3],"productId":"v1353834285","vectors":["v1159447349","v1159447069"]},"v1353834308":{"name":"Mushrooms, 227 grams","bc":[2.86,2.9,2.83,2.95,2.84,2.86,2.75,2.76,2.86,2.77,2.73,2.77],"ns":[2.88,2.99,2.67,2.95,2.96,2.9,2.72,3.1,2.94,2.93,2.75,2.79],"productId":"v1353834308","vectors":["v1159447372","v1159447092"]},"v1458869923":{"name":"Nut milk, 1.89 litres","bc":[4.28,4.37,4.28,4.3,4.43,4.45,4.44,4.48,4.32,4.4,4.48,4.46],"ns":[4.23,4.43,4.34,4.34,4.4,4.38,4.61,4.32,4.4,4.54,4.61,4.59],"productId":"v1458869923","vectors":["v1458870253","v1458870022"]},"v1458869924":{"name":"Olive oil, 1 litre","bc":[12.88,12.05,12.09,11.57,11.47,11.94,12.08,11.98,11.91,13.1,12.09,12.59],"ns":[12.95,12.07,12.42,12.36,11.54,12.45,12.23,11.8,12.31,12.97,12.24,12.94],"productId":"v1458869924","vectors":["v1458870254","v1458870023"]},"v1353834305":{"name":"Onions, 1.36 kilograms","bc":[4.4,4.77,4.71,4.92,4.82,4.9,5.16,5.27,5.35,5.29,5.08,5.15],"ns":[3.91,4.36,4.54,4.64,4.89,5.02,5.04,4.95,5.06,4.78,4.3,4.36],"productId":"v1353834305","vectors":["v1159447369","v1159447089"]},"v1353834304":{"name":"Onions, per kilogram","bc":[5.41,5.44,5.27,5.51,5.4,5.63,5.4,5.47,5.6,5.56,5.61,5.74],"ns":[6.04,6.21,5.98,6.1,6.18,6.28,5.78,5.77,5.9,5.93,6.01,5.92],"productId":"v1353834304","vectors":["v1159447368","v1159447088"]},"v1353834332":{"name":"Orange juice, 2 litres","bc":[6.48,6.39,6.56,6.47,6.32,6.17,6.08,6.15,6.23,6.38,6.46,6.43],"ns":[6.54,6.33,6.41,6.48,6.36,6.3,6.31,6.2,6.25,6.28,6.26,6.29],"productId":"v1353834332","vectors":["v1353834701","v1353834442"]},"v1353834293":{"name":"Oranges, 1.36 kilograms","bc":[6.57,6.36,5.68,5.46,6.4,6.52,6.77,6.74,6.46,6.48,5.94,7.03],"ns":[6.31,7.12,6.61,6.16,5.61,5.55,6.59,6.23,7.22,7.43,5.73,6.07],"productId":"v1353834293","vectors":["v1159447357","v1159447077"]},"v1353834292":{"name":"Oranges, per kilogram","bc":[4.99,4.43,3.65,3.52,4.5,4.48,4.63,4.67,4.55,4.63,4.42,5.29],"ns":[5.2,5.51,5.18,4.99,5.57,5.56,5.77,5.92,5.56,5.53,5.02,5.19],"productId":"v1353834292","vectors":["v1159447356","v1159447076"]},"v1458869925":{"name":"Pasta sauce, 650 millilitres","bc":[3.27,3.36,3.28,3.35,3.27,3.31,3.3,3.21,3.37,3.43,3.32,3.53],"ns":[3.16,3.28,3.19,3.22,2.97,3.2,3.16,3.14,3.34,3.02,3.13,3.17],"productId":"v1458869925","vectors":["v1458870255","v1458870024"]},"v1353834338":{"name":"Peanut butter, 1 kilogram","bc":[6.32,6.23,6.08,5.88,6.26,6.34,6.35,6.27,5.92,6.18,6.12,6.0],"ns":[6.26,6.08,5.85,5.55,6.05,6.09,6.13,6.13,5.65,6.07,5.91,5.69],"productId":"v1353834338","vectors":["v1353834707","v1353834448"]},"v1458869926":{"name":"Peanuts, 450 grams","bc":[4.52,4.52,4.42,4.53,4.67,4.72,4.6,4.5,4.25,4.35,4.37,4.47],"ns":[4.43,4.47,4.46,4.51,4.6,4.51,4.52,4.45,4.34,4.45,4.39,4.44],"productId":"v1458869926","vectors":["v1458870256","v1458870025"]},"v1353834295":{"name":"Pears, per kilogram","bc":[6.17,6.12,6.03,5.81,6.46,6.43,6.26,6.34,6.48,6.15,5.56,6.51],"ns":[6.17,6.59,6.43,6.28,6.34,6.17,6.29,6.58,6.72,7.15,6.52,6.23],"productId":"v1353834295","vectors":["v1159447359","v1159447079"]},"v1353834310":{"name":"Peppers, per kilogram","bc":[9.44,10.09,9.71,9.55,9.71,9.5,9.18,8.14,8.08,7.04,6.23,7.5],"ns":[9.03,9.21,9.02,8.69,8.72,9.41,8.87,8.83,9.22,7.58,7.5,7.31],"productId":"v1353834310","vectors":["v1159447374","v1159447094"]},"v1353834275":{"name":"Pork loin cuts, per kilogram","bc":[10.06,10.17,9.81,9.84,9.85,10.27,9.83,9.67,9.78,9.51,9.95,9.68],"ns":[9.69,10.18,10.16,9.74,9.84,10.2,10.68,11.26,10.41,10.52,9.23,9.84],"productId":"v1353834275","vectors":["v1159447339","v1159447059"]},"v1353834276":{"name":"Pork rib cuts, per kilogram","bc":[9.92,9.62,9.88,9.35,9.48,9.1,9.69,10.53,10.08,10.52,10.06,11.19],"ns":[10.48,10.39,9.33,10.34,9.38,9.74,9.63,10.04,10.41,9.88,10.17,9.84],"productId":"v1353834276","vectors":["v1159447340","v1159447060"]},"v1353834312":{"name":"Pork shoulder cuts, per kilogram","bc":[8.61,8.88,7.27,7.18,9.44,9.77,10.07,10.78,10.14,9.84,7.19,10.0],"ns":[8.03,9.34,8.57,8.83,7.85,8.29,8.37,9.41,8.26,8.4,7.71,8.64],"productId":"v1353834312","vectors":["v1353834681","v1353834422"]},"v1353834300":{"name":"Potatoes, 4.54 kilograms","bc":[6.87,6.45,6.96,7.11,7.59,7.79,7.77,7.96,7.87,7.63,6.77,6.53],"ns":[5.09,4.88,5.49,5.13,5.19,5.41,5.88,5.78,5.64,5.66,4.71,4.68],"productId":"v1353834300","vectors":["v1159447364","v1159447084"]},"v1353834316":{"name":"Potatoes, per kilogram","bc":[4.93,4.93,4.98,5.01,5.07,5.14,5.11,4.99,5.13,5.04,4.79,4.64],"ns":[5.48,5.56,5.57,5.43,5.27,5.59,5.79,5.77,5.71,5.81,5.47,4.92],"productId":"v1353834316","vectors":["v1353834685","v1353834426"]},"v1353834333":{"name":"Roasted or ground coffee, 340 grams","bc":[9.68,9.56,9.51,9.91,9.48,9.33,9.61,9.35,9.69,9.53,9.66,9.44],"ns":[10.01,10.08,9.76,10.07,9.82,10.0,10.11,9.95,10.56,10.12,10.42,10.11],"productId":"v1353834333","vectors":["v1353834702","v1353834443"]},"v1353834319":{"name":"Romaine lettuce, unit","bc":[4.91,4.64,4.06,4.04,4.17,4.02,4.19,3.54,3.81,3.17,3.34,3.64],"ns":[4.31,4.29,3.9,4.04,4.1,3.94,4.53,3.45,3.37,3.52,3.38,3.57],"productId":"v1353834319","vectors":["v1353834688","v1353834429"]},"v1458869927":{"name":"Salad dressing, 475 millilitres","bc":[3.46,3.42,3.41,3.55,3.51,3.35,3.43,3.37,3.32,3.46,3.49,3.55],"ns":[3.85,3.78,3.79,3.88,3.67,3.74,3.86,3.83,3.66,3.83,3.94,3.93],"productId":"v1458869927","vectors":["v1458870257","v1458870026"]},"v1458869928":{"name":"Salad greens, 142 grams","bc":[4.9,4.92,4.9,4.99,4.79,4.95,5.0,4.99,5.01,4.94,4.94,4.91],"ns":[4.62,4.54,4.59,4.58,4.54,4.58,4.87,4.47,4.75,4.57,4.33,4.24],"productId":"v1458869928","vectors":["v1458870258","v1458870027"]},"v1458869929":{"name":"Salmon, per kilogram","bc":[34.1,32.03,32.8,34.15,32.93,33.23,33.82,34.71,34.5,37.17,36.04,37.31],"ns":[26.32,24.61,27.72,26.56,27.7,27.26,27.06,26.74,27.75,28.57,25.56,26.52],"productId":"v1458869929","vectors":["v1458870259","v1458870028"]},"v1458869930":{"name":"Salsa, 418 millilitres","bc":[4.87,4.98,4.94,4.95,4.95,5.03,4.99,5.03,4.87,5.04,5.1,5.11],"ns":[5.12,5.25,5.17,5.0,5.18,5.39,5.23,5.35,5.08,5.28,5.45,5.32],"productId":"v1458869930","vectors":["v1458870260","v1458870029"]},"v1353834347":{"name":"Shampoo, 400 millilitres","bc":[7.62,7.72,7.36,7.63,7.65,7.73,7.59,7.7,7.77,7.69,7.58,7.44],"ns":[7.13,7.39,7.04,7.16,7.13,7.21,7.22,7.34,7.4,7.32,7.32,7.07],"productId":"v1353834347","vectors":["v1353834716","v1353834457"]},"v1458869931":{"name":"Shrimp, 300 grams","bc":[7.8,7.89,7.78,7.45,7.57,7.36,7.36,7.79,6.77,7.19,7.43,7.69],"ns":[7.48,7.8,7.61,7.21,7.37,7.21,7.28,7.47,6.88,7.31,7.32,7.29],"productId":"v1458869931","vectors":["v1458870261","v1458870030"]},"v1458869932":{"name":"Soy milk, 1.89 litres","bc":[4.37,4.38,4.45,4.64,4.69,4.66,4.68,4.65,4.55,4.58,4.67,4.72],"ns":[4.15,4.43,4.51,4.48,4.53,4.52,4.73,4.49,4.58,4.74,4.7,5.07],"productId":"v1458869932","vectors":["v1458870262","v1458870031"]},"v1458869933":{"name":"Squash, per kilogram","bc":[3.98,3.88,4.09,4.25,4.35,4.58,5.22,5.03,5.02,5.18,3.26,3.03],"ns":[4.46,4.1,4.57,4.71,4.99,5.21,5.43,5.7,5.93,5.65,3.83,3.2],"productId":"v1458869933","vectors":["v1458870263","v1458870032"]},"v1458869934":{"name":"Strawberries, 454 grams","bc":[6.65,6.7,4.93,4.9,3.63,4.12,4.54,4.47,4.75,5.23,5.73,5.26],"ns":[6.74,6.5,4.65,5.02,3.74,3.99,4.28,4.75,4.7,4.74,4.83,4.83],"productId":"v1458869934","vectors":["v1458870264","v1458870033"]},"v1458869935":{"name":"Sunflower seeds, 400 grams ","bc":[4.94,4.94,4.84,4.79,4.89,4.92,5.11,5.04,5.15,5.12,5.11,5.18],"ns":[5.19,5.0,5.15,5.07,5.08,4.66,5.05,5.13,5.27,5.21,5.31,5.48],"productId":"v1458869935","vectors":["v1458870265","v1458870034"]},"v1353834317":{"name":"Sweet potatoes, per kilogram","bc":[5.37,3.98,5.42,5.31,4.84,4.8,5.43,5.49,5.7,5.73,5.03,4.32],"ns":[4.43,4.65,4.87,4.78,4.44,4.4,4.96,5.09,5.22,5.28,4.45,3.92],"productId":"v1353834317","vectors":["v1353834686","v1353834427"]},"v1353834334":{"name":"Tea (20 bags)","bc":[4.26,4.16,4.61,4.49,4.39,4.37,4.56,4.6,4.62,4.42,4.51,4.35],"ns":[4.56,4.5,4.85,4.84,4.62,4.76,4.81,5.04,5.0,4.74,4.87,4.59],"productId":"v1353834334","vectors":["v1353834703","v1353834444"]},"v1458869936":{"name":"Tofu, 350 grams ","bc":[2.98,3.07,2.97,2.91,3.21,3.15,3.15,3.04,3.16,3.06,2.97,3.07],"ns":[2.96,3.01,2.9,2.96,3.02,3.11,3.01,2.87,3.06,2.99,2.95,3.1],"productId":"v1458869936","vectors":["v1458870266","v1458870035"]},"v1353834301":{"name":"Tomatoes, per kilogram","bc":[5.4,5.6,5.67,5.57,5.8,5.82,6.47,5.07,5.01,4.67,4.75,5.12],"ns":[6.18,6.58,6.69,6.68,6.3,6.76,7.88,6.46,5.99,5.56,5.48,5.67],"productId":"v1353834301","vectors":["v1159447365","v1159447085"]},"v1353834346":{"name":"Toothpaste, 100 millilitres","bc":[4.35,4.39,4.4,4.56,4.47,4.27,4.71,4.84,4.65,4.78,4.65,4.76],"ns":[4.45,4.42,4.33,4.73,4.58,4.42,4.73,4.71,4.68,4.8,4.62,4.74],"productId":"v1353834346","vectors":["v1353834715","v1353834456"]},"v1353834336":{"name":"Vegetable oil, 3 litres","bc":[12.0,10.43,11.8,11.9,11.25,10.53,10.49,10.73,11.91,12.29,10.61,13.4],"ns":[12.58,12.92,11.96,11.3,11.85,11.6,11.04,11.48,12.09,12.14,12.38,12.56],"productId":"v1353834336","vectors":["v1353834705","v1353834446"]},"v1353834329":{"name":"Wheat flour, 2.5 kilograms","bc":[5.09,5.21,5.59,5.49,5.07,5.37,5.59,5.49,5.42,5.5,5.25,5.29],"ns":[5.3,5.39,5.93,5.88,5.02,5.51,5.79,5.67,5.75,5.84,5.33,5.37],"productId":"v1353834329","vectors":["v1353834698","v1353834439"]},"v1353834326":{"name":"White bread, 675 grams","bc":[3.91,3.93,4.11,4.0,4.12,3.86,3.82,4.17,4.04,4.04,3.92,3.95],"ns":[3.82,3.74,3.78,3.85,3.75,3.76,3.76,3.72,3.73,3.68,3.72,3.86],"productId":"v1353834326","vectors":["v1353834695","v1353834436"]},"v1458869937":{"name":"White rice, 2 kilograms","bc":[9.28,8.77,8.79,9.08,8.44,8.87,8.91,8.66,8.9,9.05,8.57,8.89],"ns":[10.69,10.23,10.27,10.59,10.07,10.58,10.65,10.23,10.46,10.44,9.93,10.39],"productId":"v1458869937","vectors":["v1458870267","v1458870036"]},"v1353834330":{"name":"White sugar, 2 kilograms","bc":[3.26,3.47,3.47,3.39,2.59,3.13,3.15,2.93,2.53,3.04,2.81,3.01],"ns":[3.09,2.89,3.45,3.05,2.35,3.14,3.28,2.94,2.71,3.14,2.61,2.76],"productId":"v1353834330","vectors":["v1353834699","v1353834440"]},"v1353834277":{"name":"Whole chicken, per kilogram","bc":[8.03,9.7,9.58,8.6,9.33,8.67,10.06,9.13,8.34,8.87,10.25,9.56],"ns":[7.54,8.08,8.84,8.13,8.52,8.27,8.19,7.69,7.45,7.28,7.25,7.97],"productId":"v1353834277","vectors":["v1159447341","v1159447061"]},"v1353834281":{"name":"Wieners, 400 grams","bc":[5.18,5.18,5.05,5.18,5.24,5.24,5.19,4.97,4.78,5.0,5.15,5.21],"ns":[4.55,4.57,4.54,4.25,4.5,4.6,4.7,4.49,4.64,4.55,4.44,4.43],"productId":"v1353834281","vectors":["v1159447345","v1159447065"]},"v1353834289":{"name":"Yogurt, 500 grams","bc":[3.74,3.79,3.86,3.88,3.85,3.87,3.96,3.9,3.88,3.97,3.91,4.01],"ns":[3.92,3.95,4.01,3.96,3.89,3.99,4.09,3.94,3.98,4.05,3.96,4.05],"productId":"v1353834289","vectors":["v1159447353","v1159447073"]}},"routes":{"555":[{"dir":"Westbound","v":[83.2637,44.7271]},{"dir":"Eastbound","v":[32.6921,95.6989]}],"99":[{"dir":"Westbound","v":[104.2014,61.5723]},{"dir":"Eastbound","v":[40.5211,100.2138]}],"501":[{"dir":"Northbound","v":[77.102,90.128]},{"dir":"Southbound","v":[78.103,83.3094]}],"3":[{"dir":"Northbound","v":[54.5666,44.6677]},{"dir":"Southbound","v":[26.9178,61.4987]}]}};
  const el = id => desk.querySelector('#dd-' + id);
  const fmt = (n, digits=2) => Number(n.toFixed(digits)).toLocaleString('en-CA',{maximumFractionDigits:digits});
  const money = value => '$' + value.toFixed(2);
  const monthFormat = new Intl.DateTimeFormat('en-CA',{month:'short',year:'numeric',timeZone:'UTC'});
  const monthName = key => monthFormat.format(new Date(key+'-15T12:00:00Z'));
  const svgNS='http://www.w3.org/2000/svg';
  const mint='#b0eacb', amber='#ffc18d', quiet='#bcd0c6', faint='#48635d';
  function svg(parent, tag, attrs={}, content) {
    const node=document.createElementNS(svgNS,tag);
    Object.entries(attrs).forEach(([k,v]) => node.setAttribute(k,v));
    if (content !== undefined) node.textContent=content;
    parent.append(node);
    return node;
  }
  const line=(s,x1,y1,x2,y2,attrs={})=>svg(s,'line',{x1,y1,x2,y2,stroke:faint,...attrs});
  const label=(s,x,y,t,attrs={})=>svg(s,'text',{x,y,fill:quiet,'font-size':12,'font-family':'system-ui, sans-serif',...attrs},t);
  function fillOptions(select, entries) {
    select.replaceChildren();
    for(const [value,name] of entries) select.add(new Option(name,value));
  }
  fillOptions(el('planet'),Object.entries(data.planets).map(([k,p])=>[k,p.name]));
  fillOptions(el('product'),Object.entries(data.products).map(([k,p])=>[k,p.name]));
  fillOptions(el('route'),['555','99','501','3'].map(n=>[n,'Route '+n]));
  for (const id of ['planet','play','orbit-span','clock','product','month','route']) el(id).disabled=false;
  desk.querySelectorAll('[data-peak]').forEach(button=>{button.disabled=false;});

  // PS default rows supply the planet periods and HD 181433 c eccentricity.
  // Earth uses the conventional 365.25-day comparison year and e ≈ 0.0167.
  const earthPeriod = 365.25;
  const orbitRadius = 55, centreY = 71;
  const daysFormat = new Intl.NumberFormat('en-CA', { maximumFractionDigits: 2 });
  const lapsFormat = new Intl.NumberFormat('en-CA', { maximumFractionDigits: 3 });
  const scrubber = el('clock'), playButton = el('play');
  const spanChoice = el('orbit-span'), planetChoice = el('planet');
  const diagrams = ['earth','planet'].map((key, index) => ({
    centre: index === 0 ? 86 : 274,
    track: el(key + '-track'), marker: el(key + '-mark'), trail: el(key + '-trail'),
    host: el(index === 0 ? 'sun-focus' : 'star-focus')
  }));
  let elapsedDays = 0;
  let animationFrame = null;
  let lastFrame = null;

  function selectedPlanet() { return data.planets[planetChoice.value]; }
  function timeSpan() {
    return spanChoice.value === 'planet' ? selectedPlanet().days : earthPeriod;
  }
  function orbitPoint(centre, eccentricity, laps) {
    const mean = 2 * Math.PI * (laps % 1);
    let anomaly = mean;
    // Solve Kepler's equation M = E − e sin E in radians.
    for (let i = 0; i < 6; i++) {
      const correction = (anomaly - eccentricity * Math.sin(anomaly) - mean) /
        (1 - eccentricity * Math.cos(anomaly));
      anomaly -= correction;
      if (Math.abs(correction) < 1e-11) break;
    }
    return [centre + orbitRadius * Math.cos(anomaly),
            centreY - orbitRadius * Math.sqrt(1 - eccentricity ** 2) * Math.sin(anomaly)];
  }
  function configureDiagram(diagram, eccentricity) {
    diagram.eccentricity = eccentricity;
    diagram.minorAxis = orbitRadius * Math.sqrt(1 - eccentricity ** 2);
    diagram.track.setAttribute('ry', diagram.minorAxis);
    diagram.host.setAttribute('transform', 'translate(' +
      (diagram.centre + orbitRadius * eccentricity) + ' ' + centreY + ')');
  }
  function position(diagram, laps) {
    const end = orbitPoint(diagram.centre, diagram.eccentricity, laps);
    diagram.marker.setAttribute('transform', 'translate(' + end.join(' ') + ')');
    const start = orbitPoint(diagram.centre, diagram.eccentricity, Math.max(0, laps - 0.065));
    diagram.trail.setAttribute('d', laps === 0 ? '' : 'M' + start.join(' ') +
      ' A' + orbitRadius + ' ' + diagram.minorAxis + ' 0 0 0 ' + end.join(' '));
  }
  function drawClock() {
    const planet = selectedPlanet();
    const earthLaps = elapsedDays / earthPeriod, planetLaps = elapsedDays / planet.days;
    position(diagrams[0], earthLaps);
    position(diagrams[1], planetLaps);
    const earthCount = lapsFormat.format(earthLaps), planetCount = lapsFormat.format(planetLaps);
    const days = daysFormat.format(elapsedDays);
    el('turns').textContent = planetCount;
    el('earth-turns').textContent = earthCount;
    el('elapsed').textContent = days;
    scrubber.value = Math.round(Number(scrubber.max) * elapsedDays / timeSpan());
    scrubber.setAttribute('aria-valuetext', days + ' Earth days');
    el('sky').setAttribute('aria-label', 'Earth orbits the Sun and ' + planet.name +
      ' orbits ' + planet.host + '. In ' + days + ' days: ' +
      earthCount + ' Earth orbits and ' + planetCount + ' planet orbits.');
  }
  function stopClock() {
    if (animationFrame !== null) cancelAnimationFrame(animationFrame);
    animationFrame = null;
    lastFrame = null;
    playButton.children[0].textContent = '▶';
    playButton.children[1].textContent = elapsedDays >= timeSpan() ? 'Replay' : 'Play';
    playButton.setAttribute('aria-label', playButton.children[1].textContent + ' orbit clock');
  }
  function orbit() {
    const planet = selectedPlanet();
    configureDiagram(diagrams[0], 0.0167);
    configureDiagram(diagrams[1], planet.eccentricity ?? 0);
    el('period').textContent = fmt(planet.days);
    el('host').textContent = planet.host;
    el('legend-planet').textContent = planet.name;
    el('planet-link').href = 'https://coolcode.ca/planetpapers/records/planets/' +
      planetChoice.value + '/#orbit-clock';
    const query = 'select pl_name,hostname,pl_orbper,pl_orbeccen,pl_refname from ps where pl_name=' +
      "'" + planet.name + "' and pl_refname like '%" + planet.bibcode + "%'";
    el('orbit-source').href = 'https://exoplanetarchive.ipac.caltech.edu/TAP/sync?' +
      new URLSearchParams({query,format:'json'});
    el('orbit-input').textContent = 'NASA’s Planetary Systems table lists a period of ' + planet.days +
      ' Earth days for ' + planet.name + ' (' + planet.reference + ').';
    const shape = planet.eccentricity === null ?
      'The catalogue gives no eccentricity for ' + planet.name + ', so its path is shown as a circle.' :
      'Measured eccentricity ' + planet.eccentricity + '. Watch it move faster near its star.';
    el('orbit-model').textContent = 'Face-on paths, each drawn to its own scale. ' + shape +
      ' Both start at the right-hand marks.';
    drawClock();
  }
  scrubber.addEventListener('input', () => {
    elapsedDays = timeSpan() * Number(scrubber.value) / Number(scrubber.max);
    stopClock();
    drawClock();
  });
  planetChoice.addEventListener('change', () => {
    elapsedDays = 0;
    stopClock();
    orbit();
  });
  spanChoice.addEventListener('change', () => {
    elapsedDays = Math.min(elapsedDays, timeSpan());
    stopClock();
    drawClock();
  });
  playButton.addEventListener('click', () => {
    if (animationFrame !== null) {
      stopClock();
      return;
    }
    if (elapsedDays >= timeSpan()) elapsedDays = 0;
    playButton.children[0].textContent = 'Ⅱ';
    playButton.children[1].textContent = 'Pause';
    playButton.setAttribute('aria-label', 'Pause orbit clock');
    const secondsPerLap = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 16 : 8;
    const daysPerSecond = Math.min(earthPeriod, selectedPlanet().days) / secondsPerLap;
    const endDay = timeSpan();
    drawClock();
    function animate(timestamp) {
      // Avoid jumping ahead after a suspended or heavily delayed browser frame.
      const delta = lastFrame === null ? 0 : Math.min(timestamp - lastFrame, 160);
      lastFrame = timestamp;
      elapsedDays = Math.min(endDay, elapsedDays + delta * daysPerSecond / 1000);
      drawClock();
      if (elapsedDays >= endDay) stopClock();
      else animationFrame = requestAnimationFrame(animate);
    }
    animationFrame = requestAnimationFrame(animate);
  });
  document.addEventListener('visibilitychange', () => { if (document.hidden) stopClock(); });

  el('count').textContent='· '+Object.keys(data.products).length+' items';
  const gap=(p,i)=>Math.round(p.bc[i]*100)-Math.round(p.ns[i]*100);
  el('gap').disabled=false;
  el('gap').onclick=()=>{
    const i=Number(el('month').value);
    el('product').value=Object.keys(data.products).reduce((a,b)=>
      Math.abs(gap(data.products[a],i))>=Math.abs(gap(data.products[b],i)) ? a : b);
    prices();
  };
  function prices() {
    const p=data.products[el('product').value], i=Number(el('month').value);
    const cents=gap(p,i);
    el('difference').textContent=p.name+' · '+(cents ?
      money(Math.abs(cents)/100)+' less on average in '+(cents>0?'Nova Scotia':'British Columbia') : 'Same average price')+' in '+monthName(data.months[i])+'.';
    el('price-bc').textContent=money(p.bc[i]);el('price-ns').textContent=money(p.ns[i]);
    el('month-label').textContent=monthName(data.months[i]);el('month').setAttribute('aria-valuetext',monthName(data.months[i]));
    const month=data.months[i], start=month+'-01';
    el('price-link').href='https://coolcode.ca/priceatlas/?'+new URLSearchParams({
      product:p.productId,areas:'BC,NS',from:month,through:month,unit:'package'
    })+'#explore';
    el('price-source').href='https://www150.statcan.gc.ca/t1/wds/rest/getDataFromVectorByReferencePeriodRange?' +
      new URLSearchParams({vectorIds:p.vectors.map(v=>'"'+v.slice(1)+'"').join(','),startRefPeriod:start,endReferencePeriod:start});
    el('price-fields').textContent=p.name+' · '+monthName(month)+'. Each dot is the monthly average in Canadian dollars for the published package. Series '+p.vectors[0]+' covers BC and '+p.vectors[1]+' covers Nova Scotia.';
    const s=el('price-chart');s.replaceChildren();
    const min=Math.min(...p.bc,...p.ns),max=Math.max(...p.bc,...p.ns);
    const tick=max-min<1?.25:max-min<3?.5:1;
    const low=Math.floor((min-.02)/tick)*tick, high=Math.ceil((max+.02)/tick)*tick;
    const x=n=>52+n*271/11,y=n=>160-(n-low)/(high-low)*121;
    label(s,3,18,'Monthly average · CAD',{'font-size':14});
    for(let j=0;j<3;j++){
      const value=low+(high-low)*j/2;line(s,52,y(value),325,y(value));label(s,46,y(value)+4,money(value),{'text-anchor':'end'});
    }
    for(const [key,col] of [['bc',mint],['ns',amber]]) {
      svg(s,'polyline',{points:p[key].map((v,n)=>x(n)+','+y(v)).join(' '),stroke:col,'stroke-width':2.6,fill:'none','stroke-linejoin':'round'});
    }
    line(s,x(i),32,x(i),164,{stroke:'#c8decf','stroke-dasharray':'3 3',opacity:.6});
    for(const [key,col] of [['bc',mint],['ns',amber]]) svg(s,'circle',{cx:x(i),cy:y(p[key][i]),r:4.3,fill:col,stroke:'#15382f','stroke-width':1.4});
    label(s,44,183,monthName(data.months[0]));label(s,325,183,monthName(data.months[11]),{'text-anchor':'end'});
    s.setAttribute('aria-label',p.name+' in '+monthName(data.months[i])+': '+money(p.bc[i])+' in British Columbia and '+money(p.ns[i])+' in Nova Scotia. Twelve months of average retail prices.');
  }
  el('product').addEventListener('change',prices);el('month').addEventListener('input',prices);

  let peak=0;
  function bus() {
    const n=el('route').value,[a,b]=data.routes[n], s=el('bus-chart');
    const [leader,follower]=a.v[peak]>=b.v[peak]?[a,b]:[b,a];
    el('lead').textContent=leader.v[peak].toFixed(1)+'%';
    el('leader').textContent=leader.dir+' peak load';
    el('points').textContent=(leader.v[peak]-follower.v[peak]).toFixed(1)+' points above '+follower.dir.toLowerCase()+'.';
    el('bus-link').href='https://coolcode.ca/routemirror/?'+new URLSearchParams({route:n,year:'2025',season:'Fall',day:'MF'})+'#chart';
    el('bus-fields').textContent='Route '+n+' · Fall 2025 weekdays · '+(peak?'15:00':'06:00')+' time band. '+
      leader.dir+' '+leader.v[peak]+'% minus '+follower.dir.toLowerCase()+' '+follower.v[peak]+'% gives the '+(leader.v[peak]-follower.v[peak]).toFixed(1)+' percentage-point gap.';
    el('bus-a').textContent=a.dir;el('bus-b').textContent=b.dir;
    desk.querySelectorAll('[data-peak]').forEach(btn=>btn.setAttribute('aria-pressed',String(Number(btn.dataset.peak)===peak)));
    s.replaceChildren();
    label(s,4,18,'Average peak load factor',{'font-size':14});
    const ceiling=Math.max(100,Math.ceil(Math.max(...a.v,...b.v)/25)*25), left=53, right=304;
    const x=v=>left+(right-left)*v/ceiling;
    [0,ceiling/2,ceiling].forEach(v=>{line(s,x(v),36,x(v),167);label(s,x(v),188,fmt(v)+'%',{'text-anchor':'middle'});});
    [0,1].forEach(j=>{
      const rowY=44+j*69;
      label(s,9,rowY+24,j===0?'AM':'PM',{'font-size':15,'font-weight':j===peak?700:550,fill:j===peak?'#fbf6e8':quiet});
      [[a,mint],[b,amber]].forEach(([dir,col],k)=>{
        const val=dir.v[j],y=rowY+k*23;
        svg(s,'rect',{x:left,y,width:x(val)-left,height:12,rx:2.5,fill:col,opacity:j===peak?1:.55});
        label(s,x(val)+4,y+10,val.toFixed(1),{'font-size':11,fill:'#f0f7ed'});
      });
    });
    s.setAttribute('aria-label','Route '+n+', fall 2025 weekdays. Morning load factors: '+a.dir+' '+fmt(a.v[0],1)+'%, '+b.dir+' '+fmt(b.v[0],1)+'%. Afternoon: '+a.dir+' '+fmt(a.v[1],1)+'%, '+b.dir+' '+fmt(b.v[1],1)+'%.');
  }
  el('route').addEventListener('change',bus);
  desk.querySelectorAll('[data-peak]').forEach(btn=>btn.addEventListener('click',()=>{peak=Number(btn.dataset.peak);bus();}));
  // Halifax counts boardings across trips. Keep its scale separate from peak loads.
  const east=JSON.parse(el('hfx-data').textContent), route=el('hfx-route'), hour=el('hfx-hour');
  const day=new Intl.DateTimeFormat('en-CA',{dateStyle:'long',timeZone:'UTC'}).format(new Date(east.day+'T12:00Z'));
  const clock=i=>String(Math.floor(i/2)%24).padStart(2,'0')+':'+(i%2?'30':'00');
  const counts=v=>v==null?'Unlisted':v.toLocaleString('en-CA');
  fillOptions(route,Object.entries(east.routes).map(([n,r])=>[n,n+' · '+r.name]));
  el('hfx-source').href=east.url;
  el('hfx-date').textContent=day+' · One service day';
  function boardings() {
    const r=east.routes[route.value], s=el('hfx-chart');
    const slots=[...Object.keys(r.Ind),...Object.keys(r.Oud)].map(Number);
    const first=Math.min(...slots), last=Math.max(...slots);
    const i=Math.min(last,Math.max(first,Number(hour.value)));
    hour.min=first;hour.max=last;hour.value=i;
    const period=clock(i)+'–'+clock(i+1)+(i>=48?' next day':'');
    hour.setAttribute('aria-valuetext',period);
    el('hfx-time').textContent=period;
    el('in').textContent=counts(r.Ind[i]);el('out').textContent=counts(r.Oud[i]);
    s.setAttribute('aria-label',r.name+' boardings, '+day+', '+period+'. Inbound '+counts(r.Ind[i])+', outbound '+counts(r.Oud[i])+'.');
    s.replaceChildren();
    const top=Math.max(100,100*Math.ceil(Math.max(...Object.values(r.Ind),...Object.values(r.Oud))/100));
    const x=n=>40+(n-first)*280/Math.max(1,last-first), y=v=>161-v*122/top;
    label(s,4,18,'Boardings per half hour',{'font-size':14});
    for(const v of [0,top/2,top]){
      line(s,40,y(v),322,y(v));label(s,34,y(v)+4,String(v),{'text-anchor':'end'});
    }
    for(let n=Math.ceil(first/8)*8;n<=last;n+=8) label(s,x(n),184,clock(n),{'text-anchor':'middle'});
    line(s,x(i),30,x(i),166,{stroke:quiet,'stroke-dasharray':'3 3'});
    for(const [series,col] of [[r.Ind,mint],[r.Oud,amber]]){
      for(let n=first;n<=last;n++){
        if(series[n]==null) continue;
        if(series[n-1]!=null) line(s,x(n-1),y(series[n-1]),x(n),y(series[n]),{stroke:col,'stroke-width':2});
        svg(s,'circle',{cx:x(n),cy:y(series[n]),r:n===i?5:1.7,fill:col,stroke:n===i?'#123532':'none'});
      }
    }
  }
  function city(isEast){
    el('vancouver').hidden=el('west-proof').hidden=isEast;
    el('halifax').hidden=el('east-proof').hidden=!isEast;
    el('east').setAttribute('aria-pressed',String(isEast));
    el('west').setAttribute('aria-pressed',String(!isEast));
  }
  el('west').onclick=()=>city(false);
  el('east').onclick=()=>city(true);
  route.onchange=hour.oninput=boardings;
  hour.max=95;hour.value=16;
  boardings();el('cities').hidden=false;
  desk.addEventListener('exhibitchange', stopClock);
  orbit();prices();bus();
})();
