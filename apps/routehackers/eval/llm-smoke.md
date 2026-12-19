# LLM smoke

модель: deepseek-flash; parser=llm в 5 из 6; ключи вне реестра: нет

| запрос | parser | ключи LLM (importance) | ключи правил | мс |
|---|---|---|---|---|
| тихий отель рядом с кафе | llm | quiet_night(preferred), food_nearby(preferred), accommodation_type(required) | accommodation_type, food_nearby, quiet_night | 2365 |
| обязательно рядом парк | llm | green_nearby(required) | green_nearby | 1122 |
| едем с детьми, нужна площадка | llm | kids_infra_nearby(required) | kids_infra_nearby | 2565 |
| командировка, рядом офисы и метро | llm | business_nearby(preferred), transit_frequency(preferred) | business_nearby, transit_frequency | 2206 |
| ывапр | rules | - | - | 1351 |
| просто хороший отель | llm | accommodation_type(required) | accommodation_type | 1182 |
