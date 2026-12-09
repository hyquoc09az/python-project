# Người phụ trách Chức năng 1: Phạm Đỗ Nhật Tâm (50.01.103.066)
# AI-assisted: Codex
"""Các ca nhỏ để cộng tay; dữ liệu giả lập không nối vào Metro thật."""
import json
import math
import csv
from pathlib import Path
from .routing import find_route
from .delay import DelayModel


def load_pilot_data(folder=None):
    if folder is None:
        folder = Path(__file__).resolve().parent.parent / 'data' / 'sample'
    path = folder / 'pilot_bus153_metro1.json'
    data = json.loads(path.read_text(encoding='utf-8'))
    for edge in data['edges']:
        if 'minutes' not in edge and 'time_min' in edge:
            edge['minutes'] = edge['time_min']
        if 'route_id' not in edge:
            edge['route_id'] = None if edge['mode'] in ('walk', 'đi bộ') else edge.get('route')
    if 'waits' not in data and 'routes' in data:
        data['waits'] = {r: info['wait_min'] for r, info in data['routes'].items() if 'wait_min' in info}
    if 'fares' not in data:
        source = data.get('metadata', {}).get('source_note', 'Bảng vé')
        an_phu_fares = data.get('metro_fares_cashless_from_an_phu', {})
        data['fares'] = {
            '153_DI': {'type': 'flat', 'amount': data['routes']['153_DI']['flat_fare_vnd'], 'source': source},
            '153_VE': {'type': 'flat', 'amount': data['routes']['153_VE']['flat_fare_vnd'], 'source': source},
            'M1_DI': {'type': 'od', 'source': source, 'prices': {'METRO_AN_PHU': an_phu_fares}},
            'M1_VE': {'type': 'od', 'source': source, 'prices': {'METRO_AN_PHU': an_phu_fares}},
        }
    return data


def pilot_case(folder=None):
    data = load_pilot_data(folder)
    return dict(edges=data['edges'], nodes=data['nodes'],
                start='B153_BINH_AN_DI', goal='METRO_BEN_THANH',
                fares=data['fares'], waits=data['waits'])


def load_multimodal_data(folder=None):
    if folder is None:
        folder = Path(__file__).resolve().parent.parent / 'data' / 'sample'
    path = folder / 'do_thi_da_phuong_thuc.json'
    return json.loads(path.read_text(encoding='utf-8'))


def multimodal_case(folder=None):
    data = load_multimodal_data(folder)
    return dict(edges=data['edges'], nodes=data['nodes'],
                start='B154_BINH_KHANH', goal='B156V_GA_HOA_HUNG',
                fares=data['fares'], waits=data['waits'])


def simulated_case(choices=False):
    edges = [
        {'from': 'A', 'to': 'B', 'mode': 'bus', 'route_id': 'SIM_BUS', 'bus_ref': '153', 'minutes': 2},
        {'from': 'B', 'to': 'C', 'mode': 'bus', 'route_id': 'SIM_BUS', 'bus_ref': '153', 'minutes': 3},
        {'from': 'C', 'to': 'D', 'mode': 'walk', 'minutes': 2},
        {'from': 'D', 'to': 'E', 'mode': 'metro', 'route_id': 'SIM_METRO', 'minutes': 3},
    ]
    if choices:
        edges += [
            {'from': 'A', 'to': 'E', 'mode': 'bus', 'route_id': 'SIM_DIRECT', 'bus_ref': '154', 'minutes': 30},
            {'from': 'A', 'to': 'E', 'mode': 'walk', 'minutes': 65},
        ]
    fares = {r: {'type': 'flat', 'amount': value, 'source': 'Giả định kiểm thử, KHÔNG phải giá vé thực tế'}
             for r, value in [('SIM_BUS', 4000), ('SIM_METRO', 6000), ('SIM_DIRECT', 7000)]}
    return dict(edges=edges, start='A', goal='E', fares=fares,
                waits={'SIM_BUS': 4, 'SIM_METRO': 3, 'SIM_DIRECT': 4}, transfer_penalty=2)


def run_demo(root, args):
    folder = root / 'data' / 'sample'
    if args.inventory:
        inventory(folder)
        return
    model = DelayModel(folder / 'do_tre_xe_buyt_mo_phong.csv')
    names = {}
    if args.route_case == 'multimodal':
        data = load_multimodal_data(folder)
        options = multimodal_case(folder)
        names = {n['id']: n['name'] for n in data['nodes']}
        options.update(delay_model=model, period=args.period, weather=args.weather)
        print('\n[1] ĐỒ THỊ MẪU ĐA PHƯƠNG THỨC: 14 ga Metro + 22 đỉnh buýt của 4 tuyến + cạnh đi bộ theo dữ liệu mẫu.')
        print(f'Mô hình Bayes: Khung giờ={args.period}, Thời tiết={args.weather}')
    elif args.route_case == 'metro':
        data = json.loads((folder / 'do_thi_metro.json').read_text(encoding='utf-8'))
        options = dict(edges=data['edges'], nodes=data['nodes'], start='M1-01', goal='M1-03', waits={'M1': 3})
        names = {n['id']: n['name'] for n in data['nodes']}
        print('\n[1] Metro 14 ga thật; thời gian cạnh ước tính; chờ 3 phút GIẢ ĐỊNH; chưa có bảng vé.')
    elif args.route_case == 'pilot':
        data = load_pilot_data(folder)
        options = pilot_case(folder)
        names = {n['id']: n['name'] for n in data['nodes']}
        print('\n[1] Ca pilot do nhóm cung cấp: Buýt 153 → Ga An Phú → Metro số 1; tọa độ, phút và vé cần đối chiếu nguồn.')
    else:
        options = simulated_case(args.route_case == 'choices')
        options.update(delay_model=model, period=args.period, weather=args.weather)
        print('\n[1] CA GIẢ LẬP: mọi cạnh, tên A–E, chờ/phạt và vé đều dùng kiểm thử.')
        print('Bayes trên dữ liệu MÔ PHỎNG:', model.evaluate())
        p = model.probability('153', args.period, args.weather)
        print(f'153: P(trễ)={p:.4f}; chờ thêm={model.expected_delay("153", args.period, args.weather):.4f} phút')
    options.update(start=args.start or options['start'], goal=args.goal or options['goal'], criterion=args.criterion)
    print('Tiêu chí:', args.criterion)
    print('Thuật toán | Phút | Vé (đồng) | Chuyển | Mở rộng | Hành trình')
    results = []
    for algorithm in ('ucs', 'astar'):
        try:
            result = find_route(**options, algorithm=algorithm)
        except ValueError as error:
            print(algorithm.upper(), ':', error)
            return
        results.append(result)
        fare = 'chưa đủ' if result['fare'] is None else str(result['fare'])
        path = ' -> '.join(names.get(n, n) for n in result['path'])
        print(f'{algorithm.upper():9} | {result["minutes"]:.4f} | {fare} | {result["transfers"]} | {result["expanded"]} | {path}')
        print('  Phương tiện:', ' -> '.join(result['modes']))
    if not all(math.isclose(a, b, abs_tol=1e-8) for a, b in zip(results[0]['objective'], results[1]['objective'])):
        raise AssertionError('UCS/A* khác chi phí: cần điều tra trước khi báo cáo')
    print('Đã kiểm tra: UCS và A* cùng chi phí tối ưu. h(A*) =', results[1]['heuristic'])
    print('Mở rộng = mỗi lần pop hợp lệ, gồm trạng thái xuống xe và đích; bỏ bản ghi lỗi thời.')


def inventory(folder):
    with (folder / 'thu_tu_tram_xe_buyt.csv').open(encoding='utf-8-sig', newline='') as file:
        rows = list(csv.DictReader(file))
    groups = sorted({(r['route_ref'], r['direction']) for r in rows})
    print('Tuyến | Chiều | Lượt xuất hiện | Tên khác nhau (casefold)')
    for route, direction in groups:
        stops = [r for r in rows if (r['route_ref'], r['direction']) == (route, direction)]
        print(route, direction, len(stops), len({r['stop_name'].casefold() for r in stops}), sep=' | ')
        assert [int(r['sequence']) for r in stops] == list(range(1, len(stops) + 1))
    print('Tổng:', len(rows), 'lượt;', len({r['stop_name'].casefold() for r in rows}), 'tên khác nhau.')
    print('Chưa phải số điểm dừng vật lý đã xác minh. Thiếu stop_id, tọa độ, thời gian, vé, chờ và lối đi bộ.')
    for index, row in enumerate(rows):
        if 'metro an phú' in row['stop_name'].casefold():
            print('Ứng viên An Phú (KHÔNG tự nối):')
            for stop in rows[index-1:index+2]:
                print(stop['stop_occurrence_id'], stop['stop_name'])
