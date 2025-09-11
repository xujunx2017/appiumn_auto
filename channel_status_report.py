import json
from datetime import datetime


def _split_str(s: str):
    if not s:
        return []
    return [x.strip() for x in str(s).split(',') if x and str(x).strip()]


def _merge_apply_artificial(row: dict):
    # 将 apvApply 的 人工通过/人工拒绝 合并为 人工；对应状态也合并为 预期人工状态
    human_ok = _split_str(row.get('人工通过', ''))
    human_rej = _split_str(row.get('人工拒绝', ''))
    row['人工'] = ','.join([*human_ok, *human_rej])

    human_ok_st = _split_str(row.get('预期人工通过状态', ''))
    human_rej_st = _split_str(row.get('预期人工拒绝状态', ''))
    row['预期人工状态'] = ','.join([*human_ok_st, *human_rej_st])


def _status_breakdown_apply(rows: list):
    # 返回: {channel: {status: count}}
    out = {}
    for r in rows:
        ch = r.get('渠道名称', '未知')
        if ch not in out:
            out[ch] = {}
        for k in ('预期通过状态', '预期拒绝状态', '预期人工通过状态', '预期人工拒绝状态'):
            for st in _split_str(r.get(k, '')):
                out[ch][st] = out[ch].get(st, 0) + 1
    return out


def _status_breakdown_draw(rows: list):
    out = {}
    for r in rows:
        ch = r.get('渠道名称', '未知')
        if ch not in out:
            out[ch] = {}
        for k in ('预期通过状态', '预期拒绝状态', '预期人工状态'):
            for st in _split_str(r.get(k, '')):
                out[ch][st] = out[ch].get(st, 0) + 1
    return out


def _two_items_or_ellipsis(items_str: str):
    items = _split_str(items_str)
    if not items:
        return '', ''
    if len(items) <= 2:
        return ', '.join(items), ', '.join(items)
    return f"{items[0]}, {items[1]} ..", ', '.join(items)


def _is_indep_yes(val) -> bool:
    return (str(val or '').strip().upper()) in ('Y', 'YES', '是')


def _is_indep_no(val) -> bool:
    return (str(val or '').strip().upper()) in ('N', 'NO', '否')


def _build_table_rows(dataset: list, is_apply: bool):
    rows_html = []
    for r in dataset:
        r = dict(r)  # copy
        if is_apply:
            _merge_apply_artificial(r)

        t_show, t_full = _two_items_or_ellipsis(r.get('通过', ''))
        ts_show, ts_full = _two_items_or_ellipsis(r.get('预期通过状态', ''))
        rj_show, rj_full = _two_items_or_ellipsis(r.get('拒绝', ''))
        rjs_show, rjs_full = _two_items_or_ellipsis(r.get('预期拒绝状态', ''))
        hr_show, hr_full = _two_items_or_ellipsis(r.get('人工', ''))
        hrs_show, hrs_full = _two_items_or_ellipsis(r.get('预期人工状态', ''))

        indep = _is_indep_yes(r.get('独立控额'))
        indep_badge = f"<span class='pill pill-{'yes' if indep else 'no'}'>{'是' if indep else '否'}</span>"

        def td(val_show, val_full, extra_cls='td-multiline'):
            display = str(val_show).replace(', ', '<br/>')
            return (
                f"<td class='{extra_cls}' title='{val_full}' data-full='{val_full}' ondblclick=\"copyShown(this)\">{display}</td>"
            )

        rows_html.append(
            """
            <tr>
                <td class="td-fixed">{序号}</td>
                <td class="td-key"><span class="key-chip name">{渠道名称}</span></td>
                <td class="td-key"><span class="key-chip code">{渠道编码}</span></td>
                <td class="td-key"><span class="key-chip code">{渠道码}</span></td>
                <td class="td-key"><span class="key-chip prod">{产品码}</span></td>
                <td class="td-center" data-sort="{indep_sort}">{indep_badge}</td>
                {t_td}{ts_td}{rj_td}{rjs_td}{hr_td}{hrs_td}
            </tr>
            """.format(
                序号=r.get('序号', ''),
                渠道名称=r.get('渠道名称', ''),
                渠道编码=r.get('渠道编码', ''),
                渠道码=r.get('渠道码', ''),
                产品码=r.get('产品码', ''),
                indep_badge=indep_badge,
                indep_sort=1 if indep else 0,
                t_td=td(t_show, t_full),
                ts_td=td(ts_show, ts_full),
                rj_td=td(rj_show, rj_full),
                rjs_td=td(rjs_show, rjs_full),
                hr_td=td(hr_show, hr_full),
                hrs_td=td(hrs_show, hrs_full),
            )
        )
    return '\n'.join(rows_html)


def _build_html(api_result: dict):
    apv_apply = api_result.get('apvApply', [])
    apv_draw = api_result.get('apvDraw', [])

    apply_status_map = _status_breakdown_apply(apv_apply)
    draw_status_map = _status_breakdown_draw(apv_draw)

    # 指标：总渠道数、独立控额渠道、通用渠道
    channels_apply = {r.get('渠道名称') for r in apv_apply}
    channels_draw = {r.get('渠道名称') for r in apv_draw}
    total_apply = len(channels_apply)
    total_draw = len(channels_draw)
    indep_apply = sum(1 for r in apv_apply if _is_indep_yes(r.get('独立控额')))
    indep_draw = sum(1 for r in apv_draw if _is_indep_yes(r.get('独立控额')))
    general_apply = sum(1 for r in apv_apply if _is_indep_no(r.get('独立控额')))
    general_draw = sum(1 for r in apv_draw if _is_indep_no(r.get('独立控额')))

    # 表格行
    table_apply_rows = _build_table_rows(apv_apply, is_apply=True) or "<tr><td colspan='12' class='td-center'>暂无数据</td></tr>"
    table_draw_rows = _build_table_rows(apv_draw, is_apply=False) or "<tr><td colspan='12' class='td-center'>暂无数据</td></tr>"

    now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    html_head = f"""<!doctype html>
<html lang='zh-CN'>
<head>
  <meta charset='utf-8'/>
  <meta name='viewport' content='width=device-width, initial-scale=1'/>
  <title>渠道状态报告</title>
  <script src='https://cdn.jsdelivr.net/npm/echarts@5.5.0/dist/echarts.min.js'></script>
  <style>
    body {{ margin:0; background:#0b1220; color:#e5e7eb; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'PingFang SC', 'Microsoft YaHei', sans-serif; }}
    .container {{ max-width: 1400px; margin: 0 auto; padding: 16px; }}
    .topbar {{ display:flex; align-items:center; justify-content:space-between; padding:16px 0; position:sticky; top:0; background:linear-gradient(180deg, rgba(11,18,32,.95), rgba(11,18,32,.6)); backdrop-filter: blur(6px); z-index:20; }}
    .title {{ font-size:22px; font-weight:800; letter-spacing:.3px; }}
    .muted {{ color:#94a3b8; }}
    .btn {{ background:#2563eb; color:#fff; border:0; padding:10px 14px; border-radius:8px; cursor:pointer; }}
    .grid-metrics {{ display:grid; grid-template-columns: repeat(6, minmax(0,1fr)); gap:14px; }}
    .card {{ background:#0f172a; border:1px solid #1f2937; border-radius:14px; padding:18px; }}
    .metric .k {{ font-size:13px; color:#94a3b8; }}
    .metric .v {{ font-size:28px; font-weight:800; margin-top:6px; }}
    .metric.clickable {{ cursor:pointer; transition: transform .08s ease; }}
    .metric.clickable:active {{ transform: scale(0.98); }}
    .section-title {{ display:flex; align-items:center; justify-content:space-between; margin:18px 0 10px; }}
    .charts {{ display:grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap:14px; }}
    .chart {{ height:420px; background:#0f172a; border:1px solid #1f2937; border-radius:14px; padding:14px; }}
    .tables {{ display:grid; grid-template-columns: repeat(1, minmax(0,1fr)); gap:14px; margin-top:14px; }}
    .table-wrap {{ background:#0f172a; border:1px solid #1f2937; border-radius:14px; overflow:auto; }}
    table {{ width:100%; border-collapse:collapse; min-width:1200px; }}
    thead th {{ position:sticky; top:0; background:#0b1220; white-space:nowrap; z-index:5; }}
    th, td {{ padding:12px 16px; border-bottom:1px solid #1f2937; font-size:13px; vertical-align:top; }}
    th {{ text-align:left; color:#cbd5e1; }}
    td.td-center {{ text-align:center; }}
    td.td-fixed {{ white-space:nowrap; }}
    .td-wrap {{ white-space:nowrap; text-overflow:ellipsis; overflow:hidden; max-width:320px; }}
    .td-multiline {{ white-space:normal; word-break:break-all; line-height:1.5; max-width:420px; }}
    .key-chip {{ display:inline-block; padding:4px 8px; border-radius:6px; background:#111827; color:#93c5fd; border:1px solid #1f2937; }}
    .key-chip.code {{ color:#fca5a5; }}
    .key-chip.prod {{ color:#a5b4fc; }}
    .pill {{ padding:2px 10px; border-radius:999px; font-weight:700; font-size:12px; }}
    .pill-yes {{ background:#052e1b; color:#34d399; border:1px solid #065f46; }}
    .pill-no {{ background:#3f1d1d; color:#fca5a5; border:1px solid #7f1d1d; }}
    .table-head {{ display:flex; align-items:center; justify-content:space-between; padding:12px 14px; border-bottom:1px solid #1f2937; position:sticky; top:0; background:#0f172a; z-index:6; }}
    .nowrap {{ white-space:nowrap; }}
    .sortable {{ cursor:pointer; }}
    .hint {{ color:#64748b; font-size:12px; }}
  </style>
</head>
<body>
  <div class='container'>
    <div class='topbar'>
      <div>
        <div class='title'>渠道状态报告 <span class='muted' style='font-size:12px;'>报告生成时间: {now_str}</span></div>
      </div>
      <div>
        <input id='channelInput' list='channelOptions' class='btn' placeholder='输入渠道名称(支持模糊匹配)' style='background:#111827; border:1px solid #1f2937; margin-right:8px; max-width:320px;'/>
        <datalist id='channelOptions'></datalist>
        <button class='btn' id='queryBtn'>查询</button>
        <button class='btn' id='downloadBtn' style='background:#16a34a; margin-left:8px;'>下载</button>
      </div>
    </div>

    <div class='grid-metrics'>
      <div class='card metric'><div class='k'>API授信 总渠道数</div><div class='v' id='applyTotal'>{total_apply}</div></div>
      <div class='card metric clickable' id='applyIndepCard'><div class='k'>API授信 独立控额渠道</div><div class='v' id='applyIndep'>{indep_apply}</div></div>
      <div class='card metric clickable' id='applyGeneralCard'><div class='k'>API授信 通用渠道</div><div class='v' id='applyGeneral'>{general_apply}</div></div>
      <div class='card metric'><div class='k'>API动支 总渠道数</div><div class='v' id='drawTotal'>{total_draw}</div></div>
      <div class='card metric clickable' id='drawIndepCard'><div class='k'>API动支 独立控额渠道</div><div class='v' id='drawIndep'>{indep_draw}</div></div>
      <div class='card metric clickable' id='drawGeneralCard'><div class='k'>API动支 通用渠道</div><div class='v' id='drawGeneral'>{general_draw}</div></div>
    </div>

    <div class='section-title'><div class='title' style='font-size:18px;'>渠道状态分布</div><div class='hint'>提示：悬停查看各渠道状态统计，双击表内单元格复制当前显示内容</div></div>
    <div class='charts'>
      <div class='chart' id='chartApply'></div>
      <div class='chart' id='chartDraw'></div>
    </div>

    <div class='tables'>
      <div class='table-wrap' id='tableApplyWrap'>
        <div class='table-head'><div class='title' style='font-size:16px;'>API授信数据</div></div>
        <table id='tableApply'>
          <thead>
            <tr>
              <th class='nowrap'>序号</th>
              <th class='nowrap'>渠道名称</th>
              <th class='nowrap'>渠道编码</th>
              <th class='nowrap'>渠道码</th>
              <th class='nowrap'>产品码</th>
              <th class='nowrap sortable' id='sortApplyIndep'>独立控额</th>
              <th class='nowrap'>通过</th>
              <th class='nowrap'>预期通过状态</th>
              <th class='nowrap'>拒绝</th>
              <th class='nowrap'>预期拒绝状态</th>
              <th class='nowrap'>人工</th>
              <th class='nowrap'>预期人工状态</th>
            </tr>
          </thead>
          <tbody>
            {table_apply_rows}
          </tbody>
        </table>
      </div>

      <div class='table-wrap' id='tableDrawWrap'>
        <div class='table-head'><div class='title' style='font-size:16px;'>API动支数据</div></div>
        <table id='tableDraw'>
          <thead>
            <tr>
              <th class='nowrap'>序号</th>
              <th class='nowrap'>渠道名称</th>
              <th class='nowrap'>渠道编码</th>
              <th class='nowrap'>渠道码</th>
              <th class='nowrap'>产品码</th>
              <th class='nowrap sortable' id='sortDrawIndep'>独立控额</th>
              <th class='nowrap'>通过</th>
              <th class='nowrap'>预期通过状态</th>
              <th class='nowrap'>拒绝</th>
              <th class='nowrap'>预期拒绝状态</th>
              <th class='nowrap'>人工</th>
              <th class='nowrap'>预期人工状态</th>
            </tr>
          </thead>
          <tbody>
            {table_draw_rows}
          </tbody>
        </table>
      </div>
    </div>
  </div>
  
"""

    js_block = r"""
  <script>
    const applyStatusMap = __APPLY_MAP__;
    const drawStatusMap = __DRAW_MAP__;
    const applyRows = __APPLY_ROWS__;
    const drawRows = __DRAW_ROWS__;

    // helpers
    function isYes(v){ const s = String(v||'').trim().toUpperCase(); return s==='Y' || s==='YES' || s==='是'; }
    function isNo(v){ const s = String(v||'').trim().toUpperCase(); return s==='N' || s==='NO' || s==='否'; }

    (function initChannels(){
      const dl = document.getElementById('channelOptions');
      const set = new Set([...applyRows, ...drawRows].map(r=>r['渠道名称']));
      [...set].sort().forEach(n=>{ const opt=document.createElement('option'); opt.value=n; dl.appendChild(opt); });
    })();

    function seriesData(map){
      return Object.entries(map).map(([name, st])=>({ name, value: Object.values(st).reduce((a,b)=>a+b,0) }));
    }

    function tooltipFormatter(map){
      return function (p){
        const stats = map[p.name] || {}; const lines = Object.entries(stats).map(([k,v])=>`${k}: ${v}`);
        return `<div style="line-height:1.6"><b>${p.name}</b><br/>状态合计: ${p.value}<br/>${lines.join('<br/>')}</div>`;
      }
    }

    const chartApply = echarts.init(document.getElementById('chartApply'));
    const chartDraw  = echarts.init(document.getElementById('chartDraw'));

    function recomputeApply(rows){ const m={}; rows.forEach(r=>{ const n=r['渠道名称']; m[n]=m[n]||{}; ['预期通过状态','预期拒绝状态','预期人工通过状态','预期人工拒绝状态'].forEach(k=>{ (r[k]||'').split(',').map(x=>x.trim()).filter(Boolean).forEach(s=>{ m[n][s]=(m[n][s]||0)+1; }); }); }); return m; }
    function recomputeDraw(rows){ const m={}; rows.forEach(r=>{ const n=r['渠道名称']; m[n]=m[n]||{}; ['预期通过状态','预期拒绝状态','预期人工状态'].forEach(k=>{ (r[k]||'').split(',').map(x=>x.trim()).filter(Boolean).forEach(s=>{ m[n][s]=(m[n][s]||0)+1; }); }); }); return m; }

    function renderCharts(aMap, dMap){
      const opt = (data, ttf) => ({
        tooltip: { trigger:'item', formatter: ttf },
        legend: { type:'scroll', textStyle:{color:'#94a3b8'}, selectedMode:'multiple' },
        series: [{ type:'pie', radius:['35%','65%'], center:['50%','55%'], data,
          itemStyle:{borderColor:'#0b1220', borderWidth:2},
          label: { show: true, color:'#e5e7eb', fontSize: 12 },
          labelLine: { show: true, length: 12, length2: 10, lineStyle:{color:'#64748b'} }
        }]
      });
      chartApply.setOption(opt(seriesData(aMap), tooltipFormatter(aMap)));
      chartDraw.setOption(opt(seriesData(dMap), tooltipFormatter(dMap)));
    }
    renderCharts(applyStatusMap, drawStatusMap);
    window.addEventListener('resize', ()=>{ chartApply.resize(); chartDraw.resize(); });

    function renderTables(tbodyId, rows, isApply){
      const tb = document.querySelector(tbodyId);
      if(rows.length===0){ tb.innerHTML = "<tr><td colspan='12' class='td-center'>暂无数据</td></tr>"; return; }
      const html = rows.map(r=>{
        let human = (r['人工']||''); let humanSt = (r['预期人工状态']||'');
        if(isApply){
          human = [r['人工通过']||'', r['人工拒绝']||''].filter(Boolean).join(',');
          humanSt = [r['预期人工通过状态']||'', r['预期人工拒绝状态']||''].filter(Boolean).join(',');
        }
        function two(str){ const arr=(str||'').split(',').map(x=>x.trim()).filter(Boolean); if(arr.length<=2) return [arr.join(', '), arr.join(', ')]; return [`${arr[0]}, ${arr[1]} ..`, arr.join(', ')]; }
        const indep = String(r['独立控额']||'').trim().toUpperCase(); const indepYes = (indep==='Y'||indep==='YES'||indep==='是'); const indepBadge = indepYes?'是':'否';
        const [tS,tF]=two(r['通过']); const [tsS,tsF]=two(r['预期通过状态']); const [rS,rF]=two(r['拒绝']); const [rsS,rsF]=two(r['预期拒绝状态']); const [hS,hF]=two(human); const [hsS,hsF]=two(humanSt);
        function td(s,f){ const content = String(s).replaceAll(', ', '<br/>'); return `<td class='td-multiline' title='${f}' data-full='${f}' ondblclick=\"copyShown(this)\">${content}</td>`; }
        return `
          <tr>
            <td class='td-fixed'>${r['序号']||''}</td>
            <td class='td-key'><span class='key-chip name'>${r['渠道名称']||''}</span></td>
            <td class='td-key'><span class='key-chip code'>${r['渠道编码']||''}</span></td>
            <td class='td-key'><span class='key-chip code'>${r['渠道码']||''}</span></td>
            <td class='td-key'><span class='key-chip prod'>${r['产品码']||''}</span></td>
            <td class='td-center' data-sort='${indepYes?1:0}'><span class='pill ${indepYes?'pill-yes':'pill-no'}'>${indepBadge}</span></td>
            ${td(tS,tF)}${td(tsS,tsF)}${td(rS,rF)}${td(rsS,rsF)}${td(hS,hF)}${td(hsS,hsF)}
          </tr>`;
      }).join('');
      tb.innerHTML = html;
    }

    function renderAll(aRows, dRows){
      renderCharts(recomputeApply(aRows), recomputeDraw(dRows));
      renderTables('#tableApply tbody', aRows, true);
      renderTables('#tableDraw tbody',  dRows,  false);
    }

    function doQuery(){
      const kw = (document.getElementById('channelInput').value || '').trim();
      const isAll = kw === '' || kw.toLowerCase() === 'all';
      function match(name){ return isAll ? true : (String(name||'').toLowerCase().includes(kw.toLowerCase())); }
      function filt(rows){ return rows.filter(r=> match(r['渠道名称'])); }
      const aRows = filt(applyRows);
      const dRows = filt(drawRows);
      renderAll(aRows, dRows);
    }
    document.getElementById('queryBtn').addEventListener('click', doQuery);
    document.getElementById('channelInput').addEventListener('keydown', (e)=>{ if(e.key==='Enter'){ doQuery(); }});

    function copyShown(el){
      // 复制单元格当前显示内容（保留换行）
      const t = (el.innerText || '').trim();
      if(!t) return;
      if(navigator.clipboard && navigator.clipboard.writeText){
        navigator.clipboard.writeText(t).then(showToast,()=>fallbackCopy(t));
      }else{ fallbackCopy(t); }
    }
    function fallbackCopy(text){
      const ta=document.createElement('textarea');
      ta.value=text; ta.style.position='fixed'; ta.style.opacity='0';
      document.body.appendChild(ta); ta.select();
      try{ document.execCommand('copy'); showToast(); }finally{ document.body.removeChild(ta); }
    }
    function showToast(){
      const toast=document.createElement('div');
      toast.textContent='复制成功';
      toast.style.cssText='position:fixed;bottom:20px;right:20px;background:#16a34a;color:#fff;padding:10px 14px;border-radius:8px;z-index:9999;';
      document.body.appendChild(toast);
      setTimeout(()=> document.body.removeChild(toast), 1600);
    }

    document.getElementById('downloadBtn').addEventListener('click', ()=>{
      const blob = new Blob([document.documentElement.outerHTML], {type:'text/html;charset=utf-8'});
      const a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'channel_status_report.html';
      a.click();
      URL.revokeObjectURL(a.href);
    });

    function bindSort(tableId, thId){
      let asc = false;
      document.getElementById(thId).addEventListener('click', ()=>{
        const tbody = document.querySelector(`#${tableId} tbody`);
        const rows = Array.from(tbody.querySelectorAll('tr'));
        rows.sort((a,b)=>{
          const av = Number(a.children[5].getAttribute('data-sort')||0);
          const bv = Number(b.children[5].getAttribute('data-sort')||0);
          return asc ? av - bv : bv - av;
        });
        asc = !asc;
        tbody.innerHTML = '';
        rows.forEach(r=>tbody.appendChild(r));
      });
    }
    bindSort('tableApply','sortApplyIndep');
    bindSort('tableDraw','sortDrawIndep');

    // 饼图联动：点击某个渠道，隐藏/显示该项，并同步另一侧
    function linkToggle(chartA, chartB){
      chartA.on('click', (p)=>{
        const name = p.name;
        const optA = chartA.getOption();
        const selA = (optA.legend && optA.legend[0] && optA.legend[0].selected) ? optA.legend[0].selected[name] !== false : true;
        const typeSelf = selA ? 'legendUnSelect' : 'legendSelect';
        chartA.dispatchAction({type:typeSelf, name});
        chartB.dispatchAction({type:typeSelf, name});
      });
    }
    linkToggle(chartApply, chartDraw);
    linkToggle(chartDraw, chartApply);

    // 图例点击联动，同步另一张图
    (function linkLegends(){
      let syncing = false;
      function bind(a,b){
        a.on('legendselectchanged', (ev)=>{
          if(syncing) return;
          syncing = true;
          const name = ev.name;
          if(ev.selected && ev.selected[name] === false){
            b.dispatchAction({type:'legendUnSelect', name});
          }else{
            b.dispatchAction({type:'legendSelect', name});
          }
          syncing = false;
        });
      }
      bind(chartApply, chartDraw);
      bind(chartDraw, chartApply);
    })();

    // 指标点击筛选
    function filterByNames(names){
      const set = new Set(names);
      const aRows = applyRows.filter(r=> set.has(r['渠道名称']));
      const dRows = drawRows.filter(r=> set.has(r['渠道名称']));
      renderAll(aRows, dRows);
    }

    function onApplyIndep(){
      const names = applyRows.filter(r=> isYes(r['独立控额'])).map(r=> r['渠道名称']);
      filterByNames(names);
    }
    function onApplyGeneral(){
      const names = applyRows.filter(r=> isNo(r['独立控额'])).map(r=> r['渠道名称']);
      filterByNames(names);
    }
    function onDrawIndep(){
      const names = drawRows.filter(r=> isYes(r['独立控额'])).map(r=> r['渠道名称']);
      filterByNames(names);
    }
    function onDrawGeneral(){
      const names = drawRows.filter(r=> isNo(r['独立控额'])).map(r=> r['渠道名称']);
      filterByNames(names);
    }

    document.getElementById('applyIndepCard').addEventListener('click', onApplyIndep);
    document.getElementById('applyGeneralCard').addEventListener('click', onApplyGeneral);
    document.getElementById('drawIndepCard').addEventListener('click', onDrawIndep);
    document.getElementById('drawGeneralCard').addEventListener('click', onDrawGeneral);
  </script>
"""

    # 将占位符替换为真实 JSON 字符串
    js_filled = (js_block
                 .replace('__APPLY_MAP__', json.dumps(apply_status_map, ensure_ascii=False))
                 .replace('__DRAW_MAP__', json.dumps(draw_status_map, ensure_ascii=False))
                 .replace('__APPLY_ROWS__', json.dumps(apv_apply, ensure_ascii=False))
                 .replace('__DRAW_ROWS__', json.dumps(apv_draw, ensure_ascii=False)))

    html = html_head + js_filled + "\n</body>\n</html>"
    return html


def main(api_result: dict):
    html = _build_html(api_result)
    return {"html_content": html}

