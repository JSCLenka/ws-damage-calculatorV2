import streamlit as st
import random
import json
import os

# ==========================================
# 1. 核心游戏引擎 (支持取消烧血与次数限制)
# ==========================================
class Card:
    def __init__(self, name, level=0, image="", code="", soul=0):
        self.name = name
        self.level = level
        self.image = image
        self.code = code
        self.soul = soul
        self.effects = []

class Effect:
    def __init__(self, trigger, action_func, max_uses=99):
        self.trigger = trigger
        self.action_func = action_func
        self.max_uses = max_uses
        self.current_uses = 0

class GameEngine:
    def __init__(self, opp_deck_size, opp_cx, opp_level, opp_clock, p_deck_size, p_trigger):
        self.opp_level = opp_level
        self.opp_clock = opp_clock
        # 初始化对手牌库
        self.opp_deck = [{"is_cx": True, "level": 0} for _ in range(opp_cx)] + \
                        [{"is_cx": False, "level": random.randint(0, 3)} for _ in range(max(0, opp_deck_size - opp_cx))]
        random.shuffle(self.opp_deck)
        self.opp_waiting_room = []
        
        # 记录触发效果的所有来源 (前排+后排+事件)
        self.all_active_cards = []

    def refresh_opp(self):
        if not self.opp_waiting_room: return
        self.opp_deck = self.opp_waiting_room.copy()
        random.shuffle(self.opp_deck)
        self.opp_waiting_room = []
        self.take_damage(1)

    def take_damage(self, amount):
        for _ in range(amount):
            self.opp_clock += 1
            if self.opp_clock >= 7:
                self.opp_level += 1
                self.opp_clock = 0

    def deal_damage(self, amount, source_card=None):
        if amount <= 0: return True
        res_zone = []
        is_cancelled = False
        for _ in range(amount):
            if not self.opp_deck: self.refresh_opp()
            if not self.opp_deck: break
            card = self.opp_deck.pop(0)
            res_zone.append(card)
            if card["is_cx"]:
                is_cancelled = True
                break
        
        if is_cancelled:
            self.opp_waiting_room.extend(res_zone)
            # 触发取消时的效果 (如小栗帽)
            if source_card:
                self.check_triggers("OnDamageCancel", source_card)
            return False
        else:
            self.take_damage(len(res_zone))
            self.opp_waiting_room.extend(res_zone)
            return True

    def check_triggers(self, timing, source_card):
        # 遍历场上所有卡牌，查看是否有在该时机触发的效果
        for card in self.all_active_cards:
            for eff in card.effects:
                if eff.trigger == timing and eff.current_uses < eff.max_uses:
                    eff.current_uses += 1
                    eff.action_func(self, card)

    def simulate_attack(self, attacker):
        self.check_triggers("OnAttack", attacker)
        # 简单模拟：魂点伤害
        self.deal_damage(attacker.soul, source_card=attacker)

# ==========================================
#  Action 注册逻辑
# ==========================================
def action_burn(eng, card, amount=1):
    eng.deal_damage(amount, source_card=None) # 烧血通常不重复触发取消效果

# ==========================================
# 2. 数据处理
# ==========================================
@st.cache_data
def load_db():
    if not os.path.exists("cards.json"): return {}
    with open("cards.json", "r", encoding="utf-8") as f:
        data = json.load(f)
    return {item["name"]: item for item in data}

RAW_DB = load_db()
CARD_OPTIONS = ["无 (Empty)"] + list(RAW_DB.keys())

def create_card_instance(name, soul, max_uses=99):
    if name not in RAW_DB: return None
    data = RAW_DB[name]
    card = Card(name=data["name"], level=int(data.get("level", 0)), 
                image=data.get("image", ""), soul=soul)
    
    # 简单的解析：如果 AI 提取的效果包含 OnDamageCancel
    for eff_data in data.get("effects", []):
        if eff_data["action"] == "Burn":
            amount = eff_data.get("args", {}).get("amount", 1)
            # 绑定烧血动作
            func = lambda eng, c, a=amount: action_burn(eng, c, a)
            card.effects.append(Effect(eff_data["trigger"], func, max_uses=max_uses))
    return card

# ==========================================
# 3. Streamlit UI
# ==========================================
st.set_page_config(page_title="WS专业斩杀演算", layout="wide")

st.markdown("""
    <style>
    .stButton > button { border-color: #ff4b4b; color: #ff4b4b; float: right; }
    .stButton > button:hover { background-color: #ff4b4b; color: white; }
    .metric-card { background-color: #f0f2f6; padding: 15px; border-radius: 10px; border-left: 5px solid #ff4b4b; }
    </style>
""", unsafe_allow_html=True)

st.title("🗡️ Weiss Schwarz 终盘斩杀演算 (专业版)")

# --- 状态设置 ---
with st.sidebar:
    st.header("🎯 对手状态")
    o_lvl = st.number_input("等级", 0, 3, 3)
    o_clk = st.number_input("时计", 0, 6, 0)
    o_deck = st.number_input("剩余牌库", 1, 50, 25)
    o_cx = st.number_input("剩余CX", 0, 8, 4)
    st.divider()
    st.header("🔥 玩家状态")
    p_deck = st.number_input("玩家牌库", 1, 50, 20)
    p_trig = st.number_input("含魂标数", 0, 50, 6)

def reset_slot(suffix, def_val):
    st.session_state[f"sel_{suffix}"] = "无 (Empty)"
    st.session_state[f"val_{suffix}"] = def_val

def render_slot(col, label, suffix, is_event=False, def_val=2):
    sel_key = f"sel_{suffix}"
    val_key = f"val_{suffix}"
    
    if sel_key not in st.session_state: st.session_state[sel_key] = "无 (Empty)"
    if val_key not in st.session_state: st.session_state[val_key] = def_val

    with col:
        h_l, h_r = st.columns([3, 1])
        h_l.write(f"**{label}**")
        h_r.button("×", key=f"btn_{suffix}", on_click=reset_slot, args=(suffix, def_val))
        
        sel = st.selectbox("卡牌", CARD_OPTIONS, key=sel_key, label_visibility="collapsed")
        
        val_label = "效果/事件发动次数" if is_event else "攻击基础魂点"
        st.caption(val_label)
        val = st.number_input(val_label, 0, 10, key=val_key, label_visibility="collapsed")
        
        if sel != "无 (Empty)":
            img = RAW_DB[sel].get("image")
            if img: st.image(img, use_container_width=True)
        else: st.info("空槽位")
        
    return sel, val

# --- 布局 ---
st.subheader("⚔️ 前排攻击 Stage")
f1, f2, f3 = st.columns(3)
p1 = render_slot(f1, "左列", "p1", def_val=2)
p2 = render_slot(f2, "中列", "p2", def_val=2)
p3 = render_slot(f3, "右列", "p3", def_val=2)

st.divider()
st.subheader("⛺ 后排支援 & 事件 (Support & Events)")
b1, b2, ev = st.columns(3)
s1 = render_slot(b1, "左后支援", "b1", def_val=0)
s2 = render_slot(b2, "右后支援", "b2", def_val=0)
e1 = render_slot(ev, "⭐ 特殊事件/效果栏", "e1", is_event=True, def_val=1)

st.divider()
iters = st.slider("模拟演算次数", 1000, 10000, 5000, step=1000)

if st.button("🚀 开始斩杀演算", use_container_width=True):
    with st.spinner("蒙特卡洛引擎高速运算中..."):
        kills = 0
        reach_3_6 = 0
        
        for _ in range(iters):
            engine = GameEngine(o_deck, o_cx, o_lvl, o_clk, p_deck, p_trig)
            
            # 载入所有参与计算的卡牌
            slots = [p1, p2, p3, s1, s2, e1]
            for idx, (name, val) in enumerate(slots):
                if name != "无 (Empty)":
                    # 对于事件栏，val 代表最大发动次数；对于攻击者，val 是魂点
                    max_u = val if idx == 5 else 99
                    soul_v = 0 if idx >= 3 else val
                    card_obj = create_card_instance(name, soul_v, max_uses=max_u)
                    if card_obj: engine.all_active_cards.append(card_obj)
            
            # 执行攻击
            front_attackers = [c for c in engine.all_active_cards if engine.all_active_cards.index(c) < 3]
            for attacker in front_attackers:
                engine.simulate_attack(attacker)
                if engine.opp_level >= 4: break
            
            # 统计结果
            if engine.opp_level >= 4:
                kills += 1
            if (engine.opp_level == 3 and engine.opp_clock == 6) or engine.opp_level >= 4:
                reach_3_6 += 1
        
        # 结果显示
        c1, c2 = st.columns(2)
        with c1:
            st.markdown('<div class="metric-card">', unsafe_allow_html=True)
            st.metric("最终斩杀成功率 (3-7+)", f"{(kills/iters)*100:.2f}%")
            st.write("使对手直接等级爆表导致输掉游戏的概率。")
            st.markdown('</div>', unsafe_allow_html=True)
        
        with c2:
            st.markdown('<div class="metric-card">', unsafe_allow_html=True)
            st.metric("打到 3-6 的概率", f"{(reach_3_6/iters)*100:.2f}%")
            st.write("使对手至少处于 3-6 状态（离死亡仅一步之遥）的概率。")
            st.markdown('</div>', unsafe_allow_html=True)

st.caption("提示：在『特殊事件栏』选择卡牌并填写发动次数，可模拟『取消时烧血』等有次数限制的补刀效果。")