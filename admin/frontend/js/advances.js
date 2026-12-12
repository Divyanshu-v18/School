(() => {
    const el = id => document.getElementById(id);
    const add = (parent, tag, text) => {
        const node = document.createElement(tag);
        node.textContent = text;
        parent.append(node);
        return node;
    };
    const money = value => Number(value).toLocaleString("en-IN", {style:"currency",currency:"INR"});
    let rows = [], page = 0, year, generation = 0;
    async function api(path, options) {
        const response = await window.authenticatedFetch(path, options);
        const data = await response.json();
        if (!response.ok) throw Error(data.detail || "Fee request failed.");
        return data;
    }
    async function details(r, adjust) {
        const box = el("advanceContent");
        const dialog = el("advanceDialog");
        box.replaceChildren();
        el("advanceTitle").textContent = r.student + " · " + r.head;
        dialog.showModal();
        try {
            const state = await api("/fees/student-payments?" + new URLSearchParams({student_id:r.student_id,academic_year:year}));
            add(box,"p","Available advance " + money(r.available));
            if (adjust) {
                const select = add(box,"select","");
                const destinations = state.rows.filter(o => o.head_id !== r.head_id && Number(o.remaining_balance)>0 && o.status !== "Upcoming" && !["Advance","Partial Advance"].includes(o.status));
                const dues = new Map();
                destinations.forEach(o => dues.set(o.head_id,o.fee_type));
                for (const [id,name] of dues) select.add(new Option(name,id));
                const amount = add(box,"input",""); amount.type="number"; amount.step="0.01"; amount.min="0.01"; amount.placeholder="Amount";
                const reason = add(box,"input",""); reason.placeholder="Reason (required)";
                const submit = add(box,"button","Preview adjustment"); submit.disabled=!dues.size;
                const key=crypto.randomUUID();
                submit.onclick=async () => {
                    try {
                        const payload={student_id:r.student_id,academic_year:year,source_head:r.head_id,destination_head:Number(select.value),amount:amount.value,reason:reason.value,request_key:key};
                        const options={method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)};
                        const preview=await api("/fees/advance-adjustments/preview",options);
                        if (!confirm("Available advance "+money(preview.before_credit)+" → "+money(preview.after_credit)+"\nDestination outstanding "+money(preview.before_due)+" → "+money(preview.after_due)+"\nConfirm adjustment?")) return;
                        submit.disabled=true;
                        await api("/fees/advance-adjustments",{...options,body:JSON.stringify({...payload,preview_revision:preview.session_revision})});
                        dialog.close();window.loadAdvances(year);
                    } catch (e) {submit.disabled=false;add(box,"p",e.message);}
                };
            } else {
                add(box,"h4","Original receipts");
                for(const p of state.receipts.filter(p=>p.head_id===r.head_id))
                    add(box,"p",`#${p.payment_id} · ${p.payment_date} · ${p.payment_mode} · ${money(p.amount_paid)} · available ${money(state.balances[p.payment_id])}`);
                add(box,"h4","Allocation history");
                const ids=new Set(state.receipts.filter(p=>p.head_id===r.head_id).map(p=>p.payment_id));
                for(const a of state.allocations.filter(a=>ids.has(a.payment_id)))
                    add(box,"p",`#${a.payment_id} · ${a.kind} · ${a.period_key} · ${money(a.amount)} · effective ${a.effective_date} · ${a.audit_time_ist ? "audited "+a.audit_time_ist : "historical processing time (as recorded): "+(a.processed_at || "unknown")} · ${a.reason || ""} ${a.kind === "adjustment" ? " · "+a.actor+" · credit "+money(a.before_credit)+" → "+money(a.after_credit)+" · outstanding "+money(a.before_due)+" → "+money(a.after_due) : ""}`);
                add(box,"h4","Future coverage");
                for(const o of state.rows.filter(o=>o.head_id===r.head_id && Number(o.advance_applied)>0))
                    add(box,"p",o.period+" · "+money(o.advance_applied)+" · "+o.status);
            }
        } catch(e) {add(box,"p",e.message);}
    }
    function draw() {
        const search=el("advanceSearch").value.toLowerCase();
        const matches=rows.filter(r => [r.student,r.admission_no].join(" ").toLowerCase().includes(search)
            && (!el("advanceClass").value || r.class_key===el("advanceClass").value)
            && (!el("advanceSection").value || r.section===el("advanceSection").value)
            && (!el("advanceHead").value || r.head===el("advanceHead").value));
        const body=el("advanceBody");body.replaceChildren();
        for (const r of matches.slice(page*25,page*25+25)) {
            const tr=add(body,"tr","");
            for (const v of [r.admission_no,r.student,r.class_key,r.section,r.head,money(r.received),money(r.utilized),money(r.available),r.last_payment]) add(tr,"td",v);
            const actions=add(tr,"td","");
            add(actions,"button","View details").onclick=()=>details(r,false);
            if(window.getAdminSession()?.user?.role==="admin" && Number(r.available)>0) add(actions,"button","Adjust advance").onclick=()=>details(r,true);
        }
        el("advanceMessage").textContent=matches.length ? matches.length+" records" : "No matching advances.";
        el("advancePrev").disabled=page===0;el("advanceNext").disabled=(page+1)*25>=matches.length;
    }
    window.loadAdvances=async selected => {
        year=selected;page=0;const current=++generation;
        rows=[];el("advanceBody").replaceChildren();el("advanceStats").replaceChildren();
        el("advanceMessage").textContent="Loading advances…";el("advanceScope").textContent="School totals · Academic year "+year;
        try {
            const data=await api("/fees/advances?academic_year="+encodeURIComponent(year));
            if(current!==generation)return;
            rows=data.rows;
            for (const [key,label] of [["received","Total advance received"],["utilized","Total advance utilized"],["available","Available balance"],["students","Students with advance"]]) {
                const card=add(el("advanceStats"),"article","");card.className="fee-stat-card";
                add(card,"span",label);add(card,"strong",key==="students"?data.summary[key]:money(data.summary[key]));
            }
            for(const [id,key,label] of [["advanceClass","class_key","All classes"],["advanceSection","section","All sections"],["advanceHead","head","All heads"]]) {
                const select=el(id);select.replaceChildren(new Option(label,""));
                for(const v of new Set(rows.map(r=>r[key]).filter(Boolean)))select.add(new Option(v,v));
            }
            draw();
        } catch(e) {if(current===generation)el("advanceMessage").textContent=e.message;}
    };
    for(const id of ["advanceSearch","advanceClass","advanceSection","advanceHead"]) el(id).oninput=()=>{page=0;draw();};
    el("advancePrev").onclick=()=>{page--;draw();};el("advanceNext").onclick=()=>{page++;draw();};
    el("advanceClose").onclick=()=>el("advanceDialog").close();
})();
