# Failure review: 20261205-202629_musique_m3.jsonl

Cases picked by src.evaluate.failures (seed 42, spread over hop groups). Questions and passages: MuSiQue, CC BY 4.0.

## Summary (read by hand, 2026-12-05)

20 failures of method 3 (agent), seed 42: 9 two-hop, 6 three-hop, 5 four-hop.

| cause | n | cases |
|---|---|---|
| A. Planner restates the question or repeats an entity it already has, so the loop stops early | 7 | 1, 2, 12, 13, 16, 17, 20 |
| B. Planner invents a bridge entity from model knowledge instead of reading the sources | 5 | 3, 10, 11, 18, 19 |
| C. All needed passages were in the answer context, but the answer step refused or stopped one link early | 5 | 4, 5, 8, 9, 14 |
| D. Answer step overrides the sources with model knowledge | 1 | 15 |
| E. Scoring or dataset artefact, not a real failure | 2 | 6, 7 |

Observations:
- Search is rarely the bottleneck. In 12 of 20 cases the planner or the answer step failed with useful passages already in hand (C, D, part of A).
- The planner almost never says "enough": 5 of 200 runs overall, and in 0 of these 20 cases, even when the evidence was complete (cases 4, 8, 14, 17). One likely reason is that the planner only sees 300-character excerpts (PLAN_EXCERPT_CHARS), and the bridge fact is often further into the passage.
- The citation check guarantees only that a retrieved id is cited, not that the cited passage supports the claim (cases 3, 15, 18, 20). The hand check of citation support (50 answers) must catch this; it is not measured automatically.
- The contains-match metric misses close answers (case 7) and aliases. Keep F1 next to it and note the artefacts.

Candidate fixes, to try on the tuning data only. None are applied yet.
1. Show the planner longer excerpts (or the top few passages in full), so it can see the bridge facts. This addresses A and B.
2. When the next query repeats, re-ask once ("that query repeats an earlier one; name the missing entity") instead of stopping. This addresses A.
3. Tell the planner that the entity it searches must appear in the sources or the question, and check this in code. This addresses B.
4. Tell the answer step that the answer may need a chain across several sources, and that it should answer the final question, not an intermediate one. This addresses C.
5. Report alias or F1-based correctness next to contains-match. This addresses E.

## 1. 2hop__109131_343058 (2 hops)

- Question: Who is the spouse of the creator of Absolutely Fabulous?
- Gold: Adrian Edmondson
- Answer: (refused: model refused)
- Correct: False; all supporting retrieved: False; stop: repeated query; 1 hop(s), 1920 tokens
- Supporting: Mirrorball (TV pilot) (mq_546662b29cb4), Absolutely Fabulous (mq_e591774ee523)
- Missed: Mirrorball (TV pilot) (mq_546662b29cb4)
- Hops:
  1. "Who is the spouse of the creator of Absolutely Fabulous?" -> supporting found: Absolutely Fabulous (mq_e591774ee523); plan: {"enough": false, "next_query": "spouse of the creator of Absolutely Fabulous"}
- Cause: A, planner restated the question. It never looked for the creator's spouse (the creator's name was in the found passage), so it stopped after 1 hop.

## 2. 2hop__822965_165304 (2 hops)

- Question: Who is the child of the actor who is a cast member of Love in Pawn?
- Gold: Kim Braden
- Answer: (refused: model refused)
- Correct: False; all supporting retrieved: False; stop: repeated query; 1 hop(s), 2206 tokens
- Supporting: Love in Pawn (mq_5e8eef7732c3), B-And-B (mq_902135b635c5)
- Missed: B-And-B (mq_902135b635c5)
- Hops:
  1. "Who is the child of the actor who is a cast member of Love in Pawn?" -> supporting found: Love in Pawn (mq_5e8eef7732c3); plan: {"enough": false, "next_query": "Who is the child of the actor who is a cast member of Love in Pawn?"}
- Cause: A, planner restated the question word for word, so it stopped after 1 hop. The actor named in 'Love in Pawn' was never searched.

## 3. 2hop__7855_7794 (2 hops)

- Question: What is the population in 2010 of they city popular with tourists?
- Gold: 8.005 million
- Answer: The population in 2010 of the city popular with tourists, San Diego, was 1,307,402.
- Correct: False; all supporting retrieved: False; stop: repeated query; 2 hop(s), 4992 tokens
- Supporting: Nanjing (mq_8f9a03a61b49), Nanjing (mq_d7844fb2fe09)
- Missed: Nanjing (mq_8f9a03a61b49), Nanjing (mq_d7844fb2fe09)
- Hops:
  1. "What is the population in 2010 of they city popular with tourists?" -> supporting found: none; plan: {"enough": false, "next_query": "population of Tucson in 2010"}
  2. "population of Tucson in 2010" -> supporting found: none; plan: {"enough": false, "next_query": "population of Tucson in 2010"}
- Cause: B, planner invented the bridge. The question is vague; the planner guessed 'Tucson', which no source supports. The supporting passages (Nanjing) were never found, and the answer uses an unrelated San Diego figure.

## 4. 2hop__32441_522949 (2 hops)

- Question: Who is the spouse of the other president Jenkins Orphanage played for that wasn't Taft?
- Gold: Edith Roosevelt
- Answer: The Jenkins Orphanage Band played in the inaugural parades of Presidents Theodore Roosevelt and William Taft. The other president besides Taft for whom the band played was Theodore Roosevelt.
- Correct: False; all supporting retrieved: True; stop: repeated query; 1 hop(s), 2576 tokens
- Supporting: Edith Derby Williams (mq_659182970672), Charleston, South Carolina (mq_c96351fd1835)
- Missed: none
- Hops:
  1. "Who is the spouse of the other president Jenkins Orphanage played for that wasn't Taft?" -> supporting found: Charleston, South Carolina (mq_c96351fd1835), Edith Derby Williams (mq_659182970672); plan: {"enough": false, "next_query": "spouse of the other president Jenkins Orphanage played for that wasn't Taft"}
- Cause: C, answer step stopped one link early. Both supporting passages were retrieved and given to the answer step, but it answered the intermediate fact (Theodore Roosevelt) instead of his spouse.

## 5. 2hop__31326_31270 (2 hops)

- Question: What is the distance in miles from Nashville to the place where Hemlock Semiconductor produces electronic components?
- Gold: 45
- Answer: (refused: model refused)
- Correct: False; all supporting retrieved: True; stop: repeated query; 2 hop(s), 4007 tokens
- Supporting: Tennessee (mq_b5460f475df3), Tennessee (mq_36caa9c2edf8)
- Missed: none
- Hops:
  1. "What is the distance in miles from Nashville to the place where Hemlock Semiconductor produces electronic components?" -> supporting found: Tennessee (mq_36caa9c2edf8), Tennessee (mq_b5460f475df3); plan: {"enough": false, "next_query": "Hemlock Semiconductor production location in Tennessee"}
  2. "Hemlock Semiconductor production location in Tennessee" -> supporting found: none; plan: {"enough": false, "next_query": "Hemlock Semiconductor production location in Tennessee"}
- Cause: C, answer step refused despite full evidence. Both Tennessee passages were in the context; the model did not combine them (location, then distance).

## 6. 2hop__398344_85513 (2 hops)

- Question: When is the next episode of the series that Steven the Sword Fighter is a part of being released?
- Gold: TBD
- Answer: The next episode of the series that Steven the Sword Fighter is a part of, 'Legs From Here to Homeworld', is scheduled for release in 2018.
- Correct: False; all supporting retrieved: True; stop: repeated query; 2 hop(s), 4173 tokens
- Supporting: Steven the Sword Fighter (mq_19cf77f3c989), List of Steven Universe episodes (mq_8a6813012296)
- Missed: none
- Hops:
  1. "When is the next episode of the series that Steven the Sword Fighter is a part of being released?" -> supporting found: Steven the Sword Fighter (mq_19cf77f3c989); plan: {"enough": false, "next_query": "next episode release date of Steven Universe"}
  2. "next episode release date of Steven Universe" -> supporting found: List of Steven Universe episodes (mq_8a6813012296); plan: {"enough": false, "next_query": "next episode release date of Steven Universe"}
- Cause: E, the gold answer is 'TBD' (a dataset quirk). The system cited the episode list and gave a date. Not a meaningful failure.

## 7. 2hop__223823_29898 (2 hops)

- Question: Which affiliate left the owner of Canadian Broadcasting Centre due to an agreement with CHBC?
- Gold: CFJC-TV in Kamloops
- Answer: CFJC-TV left the owner of Canadian Broadcasting Centre due to an agreement with CHBC.
- Correct: False; all supporting retrieved: False; stop: repeated query; 3 hop(s), 5979 tokens
- Supporting: African Guitar Summit (mq_f5c7c136d217), CBC Television (mq_b89e36d23942)
- Missed: African Guitar Summit (mq_f5c7c136d217)
- Hops:
  1. "Which affiliate left the owner of Canadian Broadcasting Centre due to an agreement with CHBC?" -> supporting found: CBC Television (mq_b89e36d23942); plan: {"enough": false, "next_query": "CHBC-TV in Kelowna"}
  2. "CHBC-TV in Kelowna" -> supporting found: none; plan: {"enough": false, "next_query": "CHBC-TV in Kelowna affiliation"}
  3. "CHBC-TV in Kelowna affiliation" -> supporting found: none; plan: {"enough": false, "next_query": "CHBC-TV in Kelowna affiliation"}
- Cause: E, scoring artefact. The answer says 'CFJC-TV', the gold is 'CFJC-TV in Kamloops'. The contains-match needs the whole gold string, so an essentially correct answer counts as wrong.

## 8. 2hop__487706_40501 (2 hops)

- Question: How many refugees emigrated to the participant of Battle of Kentish Knock?
- Gold: 75,000 to 100,000
- Answer: (refused: model refused)
- Correct: False; all supporting retrieved: True; stop: repeated query; 4 hop(s), 7172 tokens
- Supporting: Battle of the Kentish Knock (mq_1c7c87eddb63), Huguenots (mq_596f8c06226e)
- Missed: none
- Hops:
  1. "How many refugees emigrated to the participant of Battle of Kentish Knock?" -> supporting found: Battle of the Kentish Knock (mq_1c7c87eddb63), Huguenots (mq_596f8c06226e); plan: {"enough": false, "next_query": "Dutch Republic"}
  2. "Dutch Republic" -> supporting found: none; plan: {"enough": false, "next_query": "How many Huguenots emigrated to the Dutch Republic"}
  3. "How many Huguenots emigrated to the Dutch Republic" -> supporting found: none; plan: {"enough": false, "next_query": "How many Huguenots emigrated to the Dutch Republic after the Battle of Kentish Knock"}
  4. "How many Huguenots emigrated to the Dutch Republic after the Battle of Kentish Knock" -> supporting found: none; plan: {"enough": false, "next_query": "How many Huguenots emigrated to the Dutch Republic after the Battle of Kentish Knock"}
- Cause: C, answer step refused despite full evidence. Both passages (Kentish Knock, Huguenots) were found in hop 1; the planner still wanted more, and the answer step refused to chain them.

## 9. 2hop__462179_643013 (2 hops)

- Question: What shares a border with the administrative territorial entity Radwanice, Polkowice County is located in?
- Gold: Gmina Gaworzyce
- Answer: Radwanice, Polkowice County is located in Lower Silesian Voivodeship.
- Correct: False; all supporting retrieved: True; stop: repeated query; 2 hop(s), 4086 tokens
- Supporting: Radwanice, Polkowice County (mq_ca12a5a899c0), Przemków Landscape Park (mq_9ca5a86b6817)
- Missed: none
- Hops:
  1. "What shares a border with the administrative territorial entity Radwanice, Polkowice County is located in?" -> supporting found: Radwanice, Polkowice County (mq_ca12a5a899c0); plan: {"enough": false, "next_query": "bordering entity of Radwanice, Polkowice County"}
  2. "bordering entity of Radwanice, Polkowice County" -> supporting found: Przemków Landscape Park (mq_9ca5a86b6817); plan: {"enough": false, "next_query": "bordering entity of Radwanice, Polkowice County"}
- Cause: C, answer step stopped one link early. It answered the province (intermediate entity) instead of what borders the gmina. Both passages were retrieved.

## 10. 3hop1__161433_33952_34099 (3 hops)

- Question: How long are the council terms in the second largest city in the US state focused by the cross-border transactions committee of the Department of Real Estate?
- Gold: four-year
- Answer: (refused: model refused)
- Correct: False; all supporting retrieved: False; stop: repeated query; 2 hop(s), 4518 tokens
- Supporting: Jeffrey Peterson (mq_d32cb425af0c), Tucson, Arizona (mq_b2d8a46c15ab), Tucson, Arizona (mq_aab7c877660d)
- Missed: Jeffrey Peterson (mq_d32cb425af0c); retrieved but not given to the answer step: Tucson, Arizona (mq_aab7c877660d)
- Hops:
  1. "How long are the council terms in the second largest city in the US state focused by the cross-border transactions committee of the Department of Real Estate?" -> supporting found: Tucson, Arizona (mq_aab7c877660d); plan: {"enough": false, "next_query": "council terms in Jersey City"}
  2. "council terms in Jersey City" -> supporting found: Tucson, Arizona (mq_b2d8a46c15ab); plan: {"enough": false, "next_query": "council terms in Jersey City"}
- Cause: B, planner invented the bridge ('Jersey City', which no source supports). One Tucson passage was also retrieved but not given to the answer step (round-robin dropped it).

## 11. 3hop1__274148_792411_51423 (3 hops)

- Question: What is the name of the castle in the birthplace of the performer of Bound by the Beauty?
- Gold: Casa Loma
- Answer: (refused: model refused)
- Correct: False; all supporting retrieved: False; stop: repeated query; 2 hop(s), 4330 tokens
- Supporting: Bound by the Beauty (mq_345e95857b41), Casa Loma (mq_b0ef13bb599d), Gavin Bradley (mq_527b60ccf51e)
- Missed: Casa Loma (mq_b0ef13bb599d), Gavin Bradley (mq_527b60ccf51e)
- Hops:
  1. "What is the name of the castle in the birthplace of the performer of Bound by the Beauty?" -> supporting found: Bound by the Beauty (mq_345e95857b41); plan: {"enough": false, "next_query": "birthplace of Jacqueline MacInnes Wood"}
  2. "birthplace of Jacqueline MacInnes Wood" -> supporting found: none; plan: {"enough": false, "next_query": "birthplace of Jacqueline MacInnes Wood"}
- Cause: B, planner invented the bridge. It guessed the performer ('Jacqueline MacInnes Wood') from its own knowledge instead of reading the found passage (the performer is Gavin Bradley), then repeated itself.

## 12. 3hop1__532517_214799_259594 (3 hops)

- Question: What country has the border troops of the country of the literature of the country of Karl Maron citizenship?
- Gold: GDR
- Answer: East Germany
- Correct: True; all supporting retrieved: False; stop: repeated query; 2 hop(s), 4818 tokens
- Supporting: Karl Maron (mq_f1a918692163), Literature of East Germany (mq_2a676c0a7c75), Heinz-Josef Große (mq_14d5f7f1e69a)
- Missed: Literature of East Germany (mq_2a676c0a7c75), Heinz-Josef Große (mq_14d5f7f1e69a)
- Hops:
  1. "What country has the border troops of the country of the literature of the country of Karl Maron citizenship?" -> supporting found: Karl Maron (mq_f1a918692163); plan: {"enough": false, "next_query": "country of Karl Maron citizenship"}
  2. "country of Karl Maron citizenship" -> supporting found: none; plan: {"enough": false, "next_query": "country of Karl Maron citizenship"}
- Cause: A, planner restated part of the question, so it stopped after 2 hops with 2 of 3 passages missing. The answer is right (East Germany = GDR) from the 1 passage plus model knowledge, so it fails only on retrieval.

## 13. 3hop2__101809_30152_20999 (3 hops)

- Question: How were those people defied by the use of new coins later removed from where Myint Myint Aye is from?
- Gold: The dynasty regrouped and defeated the Portuguese
- Answer: (refused: model refused)
- Correct: False; all supporting retrieved: False; stop: repeated query; 2 hop(s), 4382 tokens
- Supporting: Myanmar (mq_1059c68ee4b4), Ottoman Empire (mq_cf1f7f0ac3a8), Myint Myint Aye (mq_b90f5ab2db12)
- Missed: Myanmar (mq_1059c68ee4b4), Ottoman Empire (mq_cf1f7f0ac3a8)
- Hops:
  1. "How were those people defied by the use of new coins later removed from where Myint Myint Aye is from?" -> supporting found: Myint Myint Aye (mq_b90f5ab2db12); plan: {"enough": false, "next_query": "where is Myint Myint Aye from"}
  2. "where is Myint Myint Aye from" -> supporting found: none; plan: {"enough": false, "next_query": "where is Myint Myint Aye from"}
- Cause: A, planner searched an entity it already had ('where is Myint Myint Aye from'), then repeated it. It never moved on to Myanmar or the coins.

## 14. 3hop1__67704_237521_291682 (3 hops)

- Question: Who is the wife of the man who produced the documentary of the pop star who sings I Want to Rock With You?
- Gold: Liza Minnelli
- Answer: (refused: model refused)
- Correct: False; all supporting retrieved: True; stop: repeated query; 4 hop(s), 6416 tokens
- Supporting: Liza and David (mq_429f44d15eb3), Rock with You (mq_c25c8b2317d2), Michael Jackson: The Life of an Icon (mq_ceae0293876d)
- Missed: none
- Hops:
  1. "Who is the wife of the man who produced the documentary of the pop star who sings I Want to Rock With You?" -> supporting found: Michael Jackson: The Life of an Icon (mq_ceae0293876d), Rock with You (mq_c25c8b2317d2); plan: {"enough": false, "next_query": "David Gest"}
  2. "David Gest" -> supporting found: Liza and David (mq_429f44d15eb3); plan: {"enough": false, "next_query": "Who produced the documentary about Michael Jackson?"}
  3. "Who produced the documentary about Michael Jackson?" -> supporting found: none; plan: {"enough": false, "next_query": "Who is the wife of David Gest?"}
  4. "Who is the wife of David Gest?" -> supporting found: none; plan: {"enough": false, "next_query": "Who is the wife of David Gest?"}
- Cause: C, answer step refused despite full evidence. All three passages were found by hop 2 (Rock with You, Michael Jackson documentary, Liza and David). The planner kept going and the answer step still refused.

## 15. 3hop2__140194_16797_51068 (3 hops)

- Question: What actress plays the first reigning monarch from Britain to set foot in Spain on the network that aired The Dinosaurs?
- Gold: Jenna - Louise Coleman
- Answer: Judi Dench plays the first reigning monarch from Britain to set foot in Spain as Queen Victoria, and she is featured in the ITV biographical drama series Victoria, which aired on the network that produced The Dinosaurs!
- Correct: False; all supporting retrieved: True; stop: repeated query; 3 hop(s), 5649 tokens
- Supporting: The Dinosaurs! (mq_87870ad556c7), Queen Victoria (mq_e9b331a0c4c7), Jenna Coleman (mq_c45ce46e428d)
- Missed: none
- Hops:
  1. "What actress plays the first reigning monarch from Britain to set foot in Spain on the network that aired The Dinosaurs?" -> supporting found: Queen Victoria (mq_e9b331a0c4c7), The Dinosaurs! (mq_87870ad556c7); plan: {"enough": false, "next_query": "first reigning monarch from Britain to set foot in Spain"}
  2. "first reigning monarch from Britain to set foot in Spain" -> supporting found: none; plan: {"enough": false, "next_query": "actress who played Queen Victoria in Victoria & Abdul"}
  3. "actress who played Queen Victoria in Victoria & Abdul" -> supporting found: Jenna Coleman (mq_c45ce46e428d); plan: {"enough": false, "next_query": "actress who played Queen Victoria in Victoria & Abdul"}
- Cause: D, answer overrode the sources with model knowledge. The Jenna Coleman passage was retrieved, but the model answered 'Judi Dench'.

## 16. 4hop3__794915_466199_695123_72134 (4+ hops)

- Question: When did the town WIZE is licensed in become capitol of the state where Ward Township is located?
- Gold: 1839
- Answer: (refused: model refused)
- Correct: False; all supporting retrieved: False; stop: repeated query; 2 hop(s), 4298 tokens
- Supporting: Ward Township, Randolph County, Indiana (mq_e240ce9a380e), Randolph County, Illinois (mq_f69441aab42c), Springfield, Illinois (mq_f095b9050f07), WIZE (mq_d3e1fabf8c79)
- Missed: Randolph County, Illinois (mq_f69441aab42c), Springfield, Illinois (mq_f095b9050f07), WIZE (mq_d3e1fabf8c79)
- Hops:
  1. "When did the town WIZE is licensed in become capitol of the state where Ward Township is located?" -> supporting found: Ward Township, Randolph County, Indiana (mq_e240ce9a380e); plan: {"enough": false, "next_query": "capital of the state where Ward Township is located"}
  2. "capital of the state where Ward Township is located" -> supporting found: none; plan: {"enough": false, "next_query": "capital of the state where Ward Township is located"}
- Cause: A, planner restated the question, so it stopped after 2 hops. It never searched 'WIZE' itself, which names the town.

## 17. 4hop1__360072_508773_85832_745702 (4+ hops)

- Question: Who is the child of the Italian navigator who sailed for England and explored the eastern coast of the continent Francisco Bojado's birthplace is located?
- Gold: Sebastian Cabot
- Answer: (refused: model refused)
- Correct: False; all supporting retrieved: False; stop: repeated query; 2 hop(s), 4093 tokens
- Supporting: Francisco Bojado (mq_579b19ea2fd1), Paula Santiago (mq_18f326575ce6), John Cabot (mq_d73be40535bf), Sebastian Cabot (explorer) (mq_4c25ce78978e)
- Missed: Paula Santiago (mq_18f326575ce6)
- Hops:
  1. "Who is the child of the Italian navigator who sailed for England and explored the eastern coast of the continent Francisco Bojado's birthplace is located?" -> supporting found: Francisco Bojado (mq_579b19ea2fd1), John Cabot (mq_d73be40535bf), Sebastian Cabot (explorer) (mq_4c25ce78978e); plan: {"enough": false, "next_query": "child of Giovanni Caboto"}
  2. "child of Giovanni Caboto" -> supporting found: none; plan: {"enough": false, "next_query": "child of Giovanni Caboto"}
- Cause: A, the evidence was nearly complete in hop 1 (3 of 4 passages, including John and Sebastian Cabot). The planner never said 'enough'; it repeated, and the answer step refused.

## 18. 4hop1__860115_798482_131926_13165 (4+ hops)

- Question: What treaty ceded territory to the US extending west to the river by the city sharing a border with Elizabeth Berg's birthplace?
- Gold: Treaty of Paris
- Answer: The Treaty of Guadalupe Hidalgo ceded territory to the US extending west to the river by the city sharing a border with Elizabeth Berg's birthplace.
- Correct: False; all supporting retrieved: False; stop: repeated query; 3 hop(s), 5547 tokens
- Supporting: Elizabeth Berg (author) (mq_7fce08db318c), Newgate Education Center (mq_4a1eb43821e2), Military history of the United States (mq_a24dcd7cbe81), Minneapolis (mq_6325312f070b)
- Missed: Newgate Education Center (mq_4a1eb43821e2)
- Hops:
  1. "What treaty ceded territory to the US extending west to the river by the city sharing a border with Elizabeth Berg's birthplace?" -> supporting found: Elizabeth Berg (author) (mq_7fce08db318c), Military history of the United States (mq_a24dcd7cbe81); plan: {"enough": false, "next_query": "Treaty of Cahuenga"}
  2. "Treaty of Cahuenga" -> supporting found: none; plan: {"enough": false, "next_query": "Treaty ceding territory to the US west of the river by the city sharing a border with Saint Paul, Minnesota"}
  3. "Treaty ceding territory to the US west of the river by the city sharing a border with Saint Paul, Minnesota" -> supporting found: Minneapolis (mq_6325312f070b); plan: {"enough": false, "next_query": "Treaty ceding territory to the US west of the river by the city sharing a border with Saint Paul, Minnesota"}
- Cause: B, planner invented the bridge ('Treaty of Cahuenga') and the answer invented 'Treaty of Guadalupe Hidalgo'. Minneapolis was found later, but the chain to the treaty was not followed.

## 19. 4hop1__9007_698949_157828_239539 (4+ hops)

- Question: The original language of the film titled and about the city of Tito's final resting place is the co-official language of a country. Where are the headquarters for that country's national radio and TV broadcaster?
- Gold: Pristina
- Answer: The headquarters for the national radio and TV broadcaster of Serbia, where Serbian is the co-official language, is in Belgrade.
- Correct: False; all supporting retrieved: False; stop: repeated query; 2 hop(s), 4307 tokens
- Supporting: Media in Pristina (mq_4d68ddab51ca), Serbian language (mq_c95301ef7483), Josip Broz Tito (mq_9a4df36562dd), Belgrade (film) (mq_da5d0ec0dad8)
- Missed: Media in Pristina (mq_4d68ddab51ca)
- Hops:
  1. "The original language of the film titled and about the city of Tito's final resting place is the co-official language of a country. Where are the headquarters for that country's national radio and TV broadcaster?" -> supporting found: Josip Broz Tito (mq_9a4df36562dd), Serbian language (mq_c95301ef7483); plan: {"enough": false, "next_query": "capital of Serbia"}
  2. "capital of Serbia" -> supporting found: Belgrade (film) (mq_da5d0ec0dad8); plan: {"enough": false, "next_query": "capital of Serbia"}
- Cause: B, planner invented the bridge. It jumped to 'capital of Serbia' from model knowledge instead of finding which country has Serbian as a co-official language (Kosovo), so 'Media in Pristina' was never searched.

## 20. 4hop1__444892_32392_823060_610794 (4+ hops)

- Question: In what county is the city that shares a border with the capital of the state where Levi Casey was born?
- Gold: Richland County
- Answer: The city that shares a border with the capital of the state where Levi Casey was born is in Baranya County.
- Correct: False; all supporting retrieved: False; stop: repeated query; 2 hop(s), 4634 tokens
- Supporting: Forest Acres, South Carolina (mq_d52132abaf01), WWNQ (mq_72b18297aefc), Levi Casey (politician) (mq_33e44009ca62), Charleston, South Carolina (mq_f48a0d225df8)
- Missed: Forest Acres, South Carolina (mq_d52132abaf01), WWNQ (mq_72b18297aefc), Charleston, South Carolina (mq_f48a0d225df8)
- Hops:
  1. "In what county is the city that shares a border with the capital of the state where Levi Casey was born?" -> supporting found: Levi Casey (politician) (mq_33e44009ca62); plan: {"enough": false, "next_query": "capital of the state where Levi Casey was born"}
  2. "capital of the state where Levi Casey was born" -> supporting found: none; plan: {"enough": false, "next_query": "capital of the state where Levi Casey was born"}
- Cause: A, planner restated the question, so it stopped after 2 hops with 3 of 4 passages missing. The answer ('Baranya County', in Hungary) comes from nowhere in the sources, which means the citation check passed while the content was unsupported.

