# Người phụ trách Chức năng 1: Phạm Đỗ Nhật Tâm (50.01.103.066)
# AI-assisted: Codex
"""Chạy: python -m unittest -v test_routing"""
import json
import math
import os
import subprocess
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from src.routing import find_route
from src.route_demo import simulated_case, pilot_case, multimodal_case
from src.delay import DelayModel

ROOT = Path(__file__).resolve().parent


class RoutingTests(unittest.TestCase):
    def test_metro_full_trip_uses_one_ticket(self):
        options = multimodal_case()
        options['edges'] = [e for e in options['edges'] if e['mode'] == 'metro']
        options.update(start='M1-01', goal='M1-14', criterion='fare')
        result = find_route(**options)
        self.assertEqual(result['fare'], 19000)
        self.assertEqual(len([s for s in result['steps'] if s['action'] == 'board']), 1)

    def test_metro_all_pairs(self):
        data = json.loads((ROOT / 'data/sample/do_thi_metro.json').read_text(encoding='utf-8'))
        for start in data['nodes']:
            for goal in data['nodes']:
                for criterion in ('time', 'transfers'):
                    options = dict(edges=data['edges'], nodes=data['nodes'], start=start['id'], goal=goal['id'],
                                   waits={'M1': 3}, criterion=criterion)
                    ucs = find_route(**options)
                    astar = find_route(**options, algorithm='astar')
                    self.assertTrue(all(math.isclose(a, b, abs_tol=1e-8) for a, b in zip(ucs['objective'], astar['objective'])))
        short = find_route(data['edges'], 'M1-01', 'M1-03', waits={'M1': 3})
        self.assertAlmostEqual(short['minutes'], 6.89)
        self.assertIsNone(short['fare'])

    def test_pilot_bus153_metro1_ucs_and_astar(self):
        options = pilot_case()
        for algorithm in ('ucs', 'astar'):
            result = find_route(**options, algorithm=algorithm)
            self.assertEqual(result['minutes'], 32.5)
            self.assertEqual(result['fare'], 11000)
            self.assertEqual(result['transfers'], 1)
            self.assertEqual(result['path'][0], 'B153_BINH_AN_DI')
            self.assertEqual(result['path'][-1], 'METRO_BEN_THANH')
        ucs = find_route(**options, algorithm='ucs')
        astar = find_route(**options, algorithm='astar')
        self.assertEqual(ucs['objective'], astar['objective'])

    def test_multimodal_binh_khanh_to_hoa_hung(self):
        options = multimodal_case()
        for algorithm in ('ucs', 'astar'):
            result = find_route(**options, algorithm=algorithm)
            self.assertAlmostEqual(result['minutes'], 52.16)
            self.assertEqual(result['fare'], 17000)
            self.assertEqual(result['transfers'], 2)
            self.assertEqual(result['path'][0], 'B154_BINH_KHANH')
            self.assertEqual(result['path'][-1], 'B156V_GA_HOA_HUNG')
        for criterion in ('time', 'transfers', 'fare'):
            ucs = find_route(**options, criterion=criterion, algorithm='ucs')
            astar = find_route(**options, criterion=criterion, algorithm='astar')
            self.assertTrue(all(math.isclose(a, b, abs_tol=1e-8) for a, b in zip(ucs['objective'], astar['objective'])))

    def test_multimodal_with_bayes_delay(self):
        options = multimodal_case()
        model = DelayModel(ROOT / 'data/sample/do_tre_xe_buyt_mo_phong.csv')
        options.update(delay_model=model, period='morning_peak', weather='rain')
        ucs = find_route(**options, algorithm='ucs')
        astar = find_route(**options, algorithm='astar')
        self.assertTrue(all(math.isclose(a, b, abs_tol=1e-8) for a, b in zip(ucs['objective'], astar['objective'])))
        self.assertGreater(astar['minutes'], 52.16)
        self.assertEqual(astar['fare'], 17000)
        self.assertEqual(astar['transfers'], 2)

    def test_board_stay_walk_transfer(self):
        result = find_route(**simulated_case())
        self.assertEqual(result['minutes'], 19)
        self.assertEqual(result['fare'], 10000)
        self.assertEqual(result['transfers'], 1)
        rides = [s for s in result['steps'] if s['action'] != 'alight']
        self.assertEqual([s['wait'] for s in rides], [4, 0, 0, 3])
        self.assertEqual([s['transfer'] for s in rides], [0, 0, 0, 1])

    def test_walk_preserves_last_route(self):
        data = simulated_case()
        data['edges'][3]['route_id'] = 'SIM_BUS'
        result = find_route(**data)
        self.assertEqual(result['transfers'], 0)  # Lên lại cùng tuyến: chờ/vé mới, không đổi tuyến.
        self.assertEqual(result['fare'], 8000)
        self.assertEqual(result['minutes'], 18)

    def test_three_criteria(self):
        expected = {'time': (19, 1, 10000), 'transfers': (34, 0, 7000), 'fare': (65, 0, 0)}
        for criterion, totals in expected.items():
            for algorithm in ('ucs', 'astar'):
                result = find_route(**simulated_case(True), criterion=criterion, algorithm=algorithm)
                self.assertEqual((result['minutes'], result['transfers'], result['fare']), totals)

    def test_unknown_fare_not_zero(self):
        data = simulated_case(True)
        data['fares'].pop('SIM_DIRECT')
        with self.assertRaisesRegex(ValueError, 'bảng vé'):
            find_route(**data, criterion='fare')

    def test_od_fare_paid_once(self):
        edges = [{'from': a, 'to': b, 'mode': 'metro', 'route_id': 'M', 'minutes': 1} for a, b in [('A', 'B'), ('B', 'C')]]
        prices = {a: {b: (0 if a == b else 7) for b in 'ABC'} for a in 'ABC'}
        prices['A']['C'] = 9
        fares = {'M': {'type': 'od', 'source': 'Giả lập kiểm thử', 'prices': prices}}
        result = find_route(edges, 'A', 'C', fares=fares, criterion='fare')
        self.assertEqual(result['fare'], 9)  # Không lấy 7 + 7 theo từng cạnh.

    def test_bad_heuristic_and_negative_edge(self):
        nodes = [{'id': 'A', 'lat': 0, 'lon': 0}, {'id': 'B', 'lat': 0, 'lon': 1}]
        for minutes in (-1, 0.1):
            with self.assertRaises(ValueError):
                find_route([{'from': 'A', 'to': 'B', 'mode': 'walk', 'minutes': minutes}], 'A', 'B', nodes=nodes, algorithm='astar')

    def test_bayes_train_test_separate(self):
        path = ROOT / 'data/sample/do_tre_xe_buyt_mo_phong.csv'
        model = DelayModel(path)
        self.assertEqual((len(model.train), len(model.test)), (864, 288))
        self.assertFalse({r['observation_id'] for r in model.train} & {r['observation_id'] for r in model.test})
        p = model.probability('153', 'morning_peak', 'rain')
        model.test.clear()
        self.assertEqual(p, model.probability('153', 'morning_peak', 'rain'))
        result = find_route(**simulated_case(), delay_model=model)
        self.assertAlmostEqual(result['minutes'], 19 + model.expected_delay('153', 'morning_peak', 'rain'))

    def test_run_from_other_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            project = Path(folder) / 'project_copy'
            project.mkdir()
            shutil.copy2(ROOT / 'demo.py', project / 'demo.py')
            shutil.copytree(ROOT / 'src', project / 'src', ignore=shutil.ignore_patterns('__pycache__'))
            shutil.copytree(ROOT / 'data/sample', project / 'data/sample')
            environment = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONUTF8='1')
            result = subprocess.run([sys.executable, str(project / 'demo.py'), '--feature', 'route'],
                                    cwd=folder, capture_output=True, text=True, encoding='utf-8', env=environment)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_sinh_vien_het_tien_chon_tieu_chi_re_nhat(self):
        # cuối tháng cháy túi: từ Trọ ra Trường có 3 hướng (Metro nhanh nhưng mắc, Buýt rẻ hơn, đi bộ 0đ)
        edges = [
            {'from': 'Tro', 'to': 'Truong', 'mode': 'metro', 'route_id': 'M1', 'minutes': 10},
            {'from': 'Tro', 'to': 'Truong', 'mode': 'bus', 'route_id': 'BUS_SV', 'minutes': 25},
            {'from': 'Tro', 'to': 'Truong', 'mode': 'walk', 'minutes': 55},
        ]
        fares = {
            'M1': {'type': 'flat', 'amount': 12000, 'source': 'Kịch bản tự kiểm thử'},
            'BUS_SV': {'type': 'flat', 'amount': 5000, 'source': 'Kịch bản tự kiểm thử'},
        }
        waits = {'M1': 4, 'BUS_SV': 7}

        # có đường đi bộ thì tiêu chí rẻ nhất chấp nhận cuốc bộ 55 phút cho tốn 0 đồng
        cuoc_bo = find_route(edges, 'Tro', 'Truong', fares=fares, waits=waits, criterion='fare')
        self.assertEqual(cuoc_bo['fare'], 0)
        self.assertEqual(cuoc_bo['modes'], ['walk'])

        # bỏ đường đi bộ (xa quá đi không nổi) thì chọn xe buýt 5k thay vì đi Metro 12k
        khong_di_bo = [e for e in edges if e['mode'] != 'walk']
        di_buyt = find_route(khong_di_bo, 'Tro', 'Truong', fares=fares, waits=waits, criterion='fare')
        self.assertEqual(di_buyt['fare'], 5000)
        self.assertEqual(di_buyt['modes'], ['bus'])

        # ngược lại, sáng sắp trễ giờ thi (chọn nhanh nhất) thì chấp nhận tốn 12k đi Metro cho lẹ
        tre_gio = find_route(khong_di_bo, 'Tro', 'Truong', fares=fares, waits=waits, criterion='time')
        self.assertEqual(tre_gio['modes'], ['metro'])
        self.assertEqual(tre_gio['minutes'], 14)  # 4 phút chờ + 10 phút chạy

    def test_troi_mua_luoi_doi_tuyen_ngoi_mot_chuyen(self):
        # trời mưa ngại xuống xe đổi trạm: ưu tiên ít chuyển tuyến sẽ chịu đi lâu hơn để ngồi thẳng 1 mạch
        ngoi_thang = find_route(**simulated_case(True), criterion='transfers')
        di_nhanh = find_route(**simulated_case(True), criterion='time')
        self.assertEqual(ngoi_thang['transfers'], 0)
        self.assertLess(ngoi_thang['transfers'], di_nhanh['transfers'])
        self.assertGreater(ngoi_thang['minutes'], di_nhanh['minutes'])

if __name__ == '__main__':
    unittest.main()
