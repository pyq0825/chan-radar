from pathlib import Path
p=Path('site/index.html'); s=p.read_text(encoding='utf-8')
if 'radar-v18-addon.js' in s: raise SystemExit(0)
assert "r.algorithm==='1.7'" in s and "['trigger','确认触发价']" in s, 'V1.7 index.html required'
s=s.replace('V1.7','V1.8').replace("'1.7'","'1.8'").replace("['trigger','确认触发价']","['trigger','二级触发价'],['major_trigger','三级参考价'],['confirm_cost','确认成本%'],['to_trigger','距触发%'],['level','确认级别']")
s=s.replace("r.rank<=n","(r.watch||r.rank<=n)").replace("(!k||r.kind===k)","(k==='watch'?r.watch:(!k||r.kind===k))")
s=s.replace('<option value="industry">行业</option><option value="concept">概念</option><option value="">全部</option>','<option value="watch">自选股</option>')
s=s.replace('<label><input type="checkbox" id="res">仅共振</label>','<input type="checkbox" id="res" hidden>')
s=s.replace('<option>刚刚确认</option>','<option>刚刚确认</option><option>确认成本过高</option>')
s=s.replace("['确认触发',chosen.trigger,'#60a5fa']","['二级触发',chosen.trigger,'#60a5fa'],['三级参考',chosen.major_trigger,'#a78bfa']")
s=s.replace('板块仍为日线。','仅个股。').replace('</main>','<section><h2>每日信号快照</h2><p>仅记录实际扫描结果；缺席不代表失效。自选股：盛达资源、奥特佳，无候选时不显示买点。</p><select id="historyDay"></select><div id="historyRows"></div></section></main>')
s=s.replace('</html>','<script src="radar-v18-addon.js"></script></html>'); p.write_text(s,encoding='utf-8')
