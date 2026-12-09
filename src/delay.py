# Người phụ trách Chức năng 1: Phạm Đỗ Nhật Tâm (50.01.103.066)
# AI-assisted: Codex
"""Naive Bayes phân loại trễ; chỉ học từ train, không gọi API."""
import csv
from collections import Counter


class DelayModel:
    fields = ('route_ref', 'period', 'weather')

    def __init__(self, path):
        with open(path, encoding='utf-8-sig', newline='') as file:
            rows = list(csv.DictReader(file))
        self.train = [r for r in rows if r['split'] == 'train']
        self.test = [r for r in rows if r['split'] == 'test']
        self.classes = Counter(r['delayed'] for r in self.train)
        self.values = {f: {r[f] for r in self.train} for f in self.fields}
        self.counts = Counter((r['delayed'], f, r[f]) for r in self.train for f in self.fields)
        self.means = {}
        for label in ('0', '1'):
            values = [float(r['delay_minutes']) for r in self.train if r['delayed'] == label]
            if not values:
                raise ValueError('Train phải có cả hai lớp trễ/không trễ')
            self.means[label] = sum(values) / len(values)

    def probability(self, route, period, weather):
        query = dict(zip(self.fields, (route, period, weather)))
        if any(query[f] not in self.values[f] for f in self.fields):
            raise ValueError('Tuyến/khung giờ/thời tiết chưa có trong train')
        scores = {}
        for label in ('0', '1'):
            score = (self.classes[label] + 1) / (len(self.train) + 2)
            for field in self.fields:
                score *= (self.counts[label, field, query[field]] + 1) / (self.classes[label] + len(self.values[field]))
            scores[label] = score
        return scores['1'] / sum(scores.values())

    def expected_delay(self, route, period, weather):
        p = self.probability(route, period, weather)
        return p * self.means['1'] + (1 - p) * self.means['0']

    def evaluate(self):
        matrix = Counter()
        brier = 0
        for row in self.test:
            p = self.probability(row['route_ref'], row['period'], row['weather'])
            actual, predicted = int(row['delayed']), int(p >= 0.5)
            matrix[actual, predicted] += 1
            brier += (p - actual)**2
        n = len(self.test)
        return {'train': len(self.train), 'test': n,
                'accuracy': (matrix[0, 0] + matrix[1, 1]) / n,
                'brier': brier / n,
                'TN': matrix[0, 0], 'FP': matrix[0, 1],
                'FN': matrix[1, 0], 'TP': matrix[1, 1]}
