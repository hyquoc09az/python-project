# Người phụ trách Chức năng 1: Phạm Đỗ Nhật Tâm (50.01.103.066)
# AI-assisted: Codex
import heapq
import math
from itertools import count


# --- Thuật toán UCS và A* ---

def ucs(start_state, start_cost, start_total, is_goal, get_neighbors):
    frontier = []
    # thêm biến dem làm thứ tự phụ để lúc bằng chi phí thì heap khỏi so sánh tuple state
    dem = 0
    heapq.heappush(frontier, (start_cost, dem, start_state))

    costs = {}
    costs[start_state] = start_cost
    totals = {}
    totals[start_state] = start_total
    previous = {}
    expanded = 0

    while len(frontier) > 0:
        cost, stt, state = heapq.heappop(frontier)

        # gặp bản ghi cũ trong heap (trước đó đã tìm được đường ngon hơn) thì bỏ qua
        if cost != costs[state]:
            continue

        expanded = expanded + 1

        if is_goal(state):
            return state, cost, totals[state], previous, expanded

        for target, new_cost, new_total, step in get_neighbors(state, totals[state]):
            # chưa đi qua hoặc tìm được đường tới target rẻ hơn thì cập nhật lại
            if target not in costs or new_cost < costs[target]:
                costs[target] = new_cost
                totals[target] = new_total
                previous[target] = (state, step)

                dem = dem + 1
                heapq.heappush(frontier, (new_cost, dem, target))

    return None


def astar(start_state, start_cost, start_total, is_goal, get_neighbors, heuristic):
    frontier = []
    dem = 0

    # A* khác UCS ở chỗ ưu tiên theo f = g + h
    h0 = heuristic(start_state)
    if h0 == 0:
        start_f = start_cost
    elif len(start_cost) == 1:
        start_f = (start_cost[0] + h0,)
    else:
        start_f = (start_cost[0] + h0, start_cost[1])

    heapq.heappush(frontier, (start_f, dem, start_cost, start_state))

    costs = {}
    costs[start_state] = start_cost
    totals = {}
    totals[start_state] = start_total
    previous = {}
    expanded = 0

    while len(frontier) > 0:
        f_score, stt, cost, state = heapq.heappop(frontier)

        if cost != costs[state]:
            continue

        expanded = expanded + 1

        if is_goal(state):
            return state, cost, totals[state], previous, expanded

        for target, new_cost, new_total, step in get_neighbors(state, totals[state]):
            if target not in costs or new_cost < costs[target]:
                costs[target] = new_cost
                totals[target] = new_total
                previous[target] = (state, step)

                h = heuristic(target)
                if h == 0:
                    new_f = new_cost
                elif len(new_cost) == 1:
                    new_f = (new_cost[0] + h,)
                else:
                    new_f = (new_cost[0] + h, new_cost[1])

                dem = dem + 1
                heapq.heappush(frontier, (new_f, dem, new_cost, target))

    return None


# --- Các hàm phụ và dựng đồ thị ---

def distance_km(a, b):
    # tính khoảng cách đường chim bay giữa 2 tọa độ theo công thức Haversine
    lat1, lat2 = math.radians(a['lat']), math.radians(b['lat'])
    dlat = lat2 - lat1
    dlon = math.radians(b['lon'] - a['lon'])
    v = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(min(1, v)))


def ticket_price(fares, route, entry, exit_node):
    rule = fares.get(route)
    if not rule or not rule.get('source'):
        return None
    # vé đồng giá (xe buýt) thì trả luôn, còn Metro thì tra theo ga lên -> ga xuống
    if rule.get('type') == 'flat':
        return rule['amount']
    return rule.get('prices', {}).get(entry, {}).get(exit_node)


def objective(minutes, transfers, fare, criterion):
    # ít chuyển hoặc rẻ nhất mà hòa nhau thì lấy số phút để so tiếp
    if criterion == 'time':
        return (minutes,)
    if criterion == 'transfers':
        return (transfers, minutes)
    return (fare, minutes)


def _route_problem(edges, start, goal, algorithm='ucs', criterion='time',
               nodes=None, fares=None, waits=None, transfer_penalty=0,
               delay_model=None, period='morning_peak', weather='rain', max_speed=120):
    if algorithm not in ('ucs', 'astar') or criterion not in ('time', 'transfers', 'fare'):
        raise ValueError('Thuật toán hoặc tiêu chí không hợp lệ')

    fares = fares or {}
    waits = waits or {}

    # dựng danh sách kề, sẵn check luôn cạnh có bị âm hay NaN không
    graph = {}
    for edge in edges:
        if not math.isfinite(edge['minutes']) or edge['minutes'] < 0:
            raise ValueError('Thời gian cạnh phải hữu hạn, không âm')
        graph.setdefault(edge['from'], []).append(edge)

    if transfer_penalty < 0 or any(w < 0 for w in waits.values()):
        raise ValueError('Chờ và phạt phải không âm')

    for rule in fares.values():
        vals = [rule['amount']] if rule.get('type') == 'flat' else []
        if rule.get('type') != 'flat':
            for row in rule.get('prices', {}).values():
                vals.extend(row.values())
        if any(v < 0 or not math.isfinite(v) for v in vals):
            raise ValueError('Giá vé phải hữu hạn, không âm')

    # nếu tìm theo tiêu chí rẻ nhất thì phải kiểm tra đủ bảng giá vé có nguồn
    if criterion == 'fare':
        checked = set()
        for edge in edges:
            if edge['mode'] in ('walk', 'đi bộ'):
                continue
            route = edge.get('route_id', edge['mode'])
            if route in checked:
                continue
            checked.add(route)
            rule = fares.get(route, {})
            if not rule.get('source'):
                raise ValueError('Chưa đủ bảng vé có nguồn để so sánh rẻ nhất')
            if rule.get('type') != 'flat':
                stops = set()
                for e in edges:
                    if e.get('route_id', e['mode']) == route:
                        stops.add(e['from'])
                        stops.add(e['to'])
                for a in stops:
                    for b in stops:
                        if ticket_price(fares, route, a, b) is None:
                            raise ValueError('Bảng vé ga lên–xuống chưa đầy đủ (kể cả quay lại ga lên)')

    positions = {}
    for n in (nodes or []):
        positions[n['id']] = n

    # chỉ bật heuristic khi chạy A* theo thời gian và có dữ liệu tọa độ
    use_h = (algorithm == 'astar' and criterion == 'time' and len(positions) > 0)
    if use_h:
        if max_speed <= 0:
            raise ValueError('Vận tốc lớn nhất phải dương')
        needed = {start, goal}
        for edge in edges:
            needed.add(edge['from'])
            needed.add(edge['to'])
        for x in needed:
            if x not in positions:
                raise ValueError('Thiếu tọa độ để dùng heuristic')
        # check chặn trên vận tốc để đảm bảo heuristic chấp nhận được (không ước lượng lố)
        for edge in edges:
            lower = distance_km(positions[edge['from']], positions[edge['to']]) / max_speed * 60
            if lower > edge['minutes'] + 1e-9:
                raise ValueError('Vận tốc heuristic chưa chặn trên vận tốc cạnh')

    def is_goal(state):
        # tới đích phải ở trạng thái đã xuống xe (current is None) thì mới chốt xong tiền vé
        node, current, _, _ = state
        return node == goal and current is None

    def heuristic(state):
        if not use_h:
            return 0
        # lấy khoảng cách chim bay chia vận tốc tối đa (120km/h) rồi đổi sang phút
        return distance_km(positions[state[0]], positions[goal]) / max_speed * 60

    def get_neighbors(state, current_total):
        # state gồm: (trạm hiện tại, tuyến đang ngồi, tuyến gần nhất trước đó, trạm lúc lên xe)
        node, current, last, entry = state
        minutes, transfers, fare = current_total
        options = []

        # đang trên xe/tàu thì cho thêm nhánh xuống xe tại chỗ để tính vé chặng vừa đi
        if current is not None:
            price = ticket_price(fares, current, entry, node)
            alight = {'action': 'alight', 'from': node, 'to': node, 'fare': price}
            options.append(((node, None, last, node), 0, 0, price, alight))

        for edge in graph.get(node, []):
            walk = edge['mode'] in ('walk', 'đi bộ')
            route = None if walk else edge.get('route_id', edge['mode'])
            # đang ngồi trên xe thì không đi bộ hay nhảy qua tuyến khác liền được, phải xuống trước
            if current is not None and route != current:
                continue

            boarding = not walk and current is None
            # vừa xuống tại ga này thì cấm lên lại chính tuyến đó để khỏi tự tách vé
            if boarding and route == last and entry == node:
                continue

            # chỉ tính chuyển tuyến khi lên một tuyến mới khác với tuyến đi trước đó (đi bộ ở giữa không làm mất dấu tuyến cũ)
            changed = 1 if (boarding and last is not None and last != route) else 0
            wait = waits.get(route, 0) if boarding else 0
            # đi xe buýt mà có mô hình Naive Bayes thì cộng thêm thời gian trễ dự kiến
            if boarding and edge['mode'] in ('bus', 'xe buýt') and delay_model:
                wait += delay_model.expected_delay(edge.get('bus_ref', route), period, weather)

            next_last = last if walk else route
            next_entry = None if walk else (node if boarding else entry)
            target = (edge['to'], route, next_last, next_entry)

            step = edge.copy()
            step['action'] = 'board' if boarding else 'travel'
            step['wait'] = wait
            step['transfer'] = changed
            options.append((target, edge['minutes'] + wait + changed * transfer_penalty, changed, 0, step))

        neighbors = []
        for target, extra_time, extra_changes, extra_fare, step in options:
            new_time = minutes + extra_time
            new_changes = transfers + extra_changes
            new_fare = None if (fare is None or extra_fare is None) else fare + extra_fare
            new_cost = objective(new_time, new_changes, new_fare, criterion)
            new_total = (new_time, new_changes, new_fare)
            neighbors.append((target, new_cost, new_total, step))
        return neighbors

    return is_goal, get_neighbors, heuristic, use_h


def find_top_routes(edges, start, goal, criterion='time', **options):
    """Tìm tối đa ba hành trình theo cùng tiêu chí, không quay lại trạm đã qua."""
    is_goal, neighbors, _, _ = _route_problem(edges, start, goal, criterion=criterion, **options)
    order = count()
    initial = (start, None, None, None)
    queue = [(objective(0, 0, 0, criterion), next(order), initial, (0, 0, 0), (start,), ())]
    results = []
    seen_routes = set()
    while queue and len(results) < 3:
        cost, _, state, total, path, legs = heapq.heappop(queue)
        if is_goal(state):
            signature = (path, legs)
            if signature not in seen_routes:
                seen_routes.add(signature)
                minutes, transfers, fare = total
                results.append(dict(path=path, legs=legs, minutes=minutes, transfers=transfers,
                                    fare=fare, objective=cost))
            continue
        for target, price, totals, step in neighbors(state, total):
            stops, lines = path, legs
            if step['action'] != 'alight':
                if state[0] == goal or target[0] in path:
                    continue
                stops = path + (target[0],)
                lines = legs + (step.get('route_id') or step['mode'],)
            heapq.heappush(queue, (price, next(order), target, totals, stops, lines))
    return results


def find_route(edges, start, goal, algorithm='ucs', criterion='time',
               nodes=None, fares=None, waits=None, transfer_penalty=0,
               delay_model=None, period='morning_peak', weather='rain', max_speed=120):
    is_goal, get_neighbors, heuristic, use_h = _route_problem(
        edges, start, goal, algorithm, criterion, nodes, fares, waits, transfer_penalty,
        delay_model, period, weather, max_speed)
    initial = (start, None, None, None)
    zero = objective(0, 0, 0, criterion)

    if algorithm == 'ucs':
        result = ucs(initial, zero, (0, 0, 0), is_goal, get_neighbors)
    else:
        result = astar(initial, zero, (0, 0, 0), is_goal, get_neighbors, heuristic)

    if result is None:
        raise ValueError(f'Không có đường từ {start} đến {goal}')

    goal_state, cost, (minutes, transfers, fare), previous, expanded = result

    # truy ngược lại từ đích về điểm đầu qua previous để dựng lại đủ các bước đi
    steps = []
    cur = goal_state
    while cur != initial:
        parent, step = previous[cur]
        steps.append(step)
        cur = parent
    steps.reverse()

    path = [start]
    modes = []
    for s in steps:
        if s['action'] != 'alight':
            path.append(s['to'])
            modes.append(s['mode'])

    return {
        'path': path, 'modes': modes, 'steps': steps,
        'minutes': minutes, 'transfers': transfers, 'fare': fare,
        'cost': cost[0], 'objective': cost, 'expanded': expanded,
        'heuristic': 'distance/max_speed' if use_h else '0'
    }
