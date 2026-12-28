"""예제 저장소를 만든다. service.cpp 는 정확히 214줄, 변경 라인은 141~143."""
import pathlib, subprocess, sys
root = pathlib.Path(sys.argv[1]); (root/"src").mkdir(parents=True, exist_ok=True)
def git(*a): subprocess.run(["git","-C",str(root),"-c","user.name=demo","-c","user.email=demo@example.invalid",*a],check=True,capture_output=True)
(root/"src/order.h").write_text('''#pragma once
#include <mutex>
#include <string>

struct Record {
    int id = 0;
    int balance = 0;
    long updated_at = 0;
};

Record* load_record(int order_id);
long now();

class OrderService {
public:
    int total() const;
    bool refund(int order_id, int amount);
    std::string label(int order_id) const;

private:
    std::mutex mutex_;
    int processed_ = 0;
};
''')
(root/"src/storage.cpp").write_text('''#include "order.h"

#include <map>

static std::map<int, Record> g_rows;

Record* load_record(int order_id) {
    auto it = g_rows.find(order_id);
    if (it == g_rows.end()) {
        return nullptr;
    }
    return &it->second;
}

long now() { return 0; }
''')
head = ['#include "order.h"','','#include <string>','','namespace {','']
body=[]
i=0
names=["tax","fee","point","coupon","shipping","deposit","penalty","bonus","margin","rebate","tariff","credit","surcharge","refundable","payable","settled","pending","holdback","discount","gross"]
while len(head)+len(body)+7 <= 128:
    n=names[i]; i+=1
    body += [f"int {n}_of(int amount) {{", f"    const int rate = {i};", "    if (amount <= 0) {", "        return 0;", "    }", "    return amount * rate / 100;", "}", ""][:8]
pre = head+body
while len(pre) < 129: pre.append("")
pre = pre[:129]
pre += ["}  // namespace",""]                       # 130,131
pre += ["int OrderService::total() const {","    return processed_;","}",""]  # 132-135
assert len(pre)==135, len(pre)
old_fn = ["// 주문 금액을 되돌린다.","","bool OrderService::refund(int order_id, int amount) {","    std::lock_guard<std::mutex> guard(mutex_);",
 "    if (amount <= 0) return false;", "    ++processed_;","    return true;","}",""]
new_fn = ["// 주문 금액을 되돌린다.","","bool OrderService::refund(int order_id, int amount) {","    std::lock_guard<std::mutex> guard(mutex_);",
 "    if (amount <= 0) return false;", "    Record* record = load_record(order_id);","    record->balance += amount;","    record->updated_at = now();","    ++processed_;","    return true;","}",""]
def tail(n):
    out=["std::string OrderService::label(int order_id) const {","    return \"order-\" + std::to_string(order_id);","}",""]
    out += ["// 반올림 보조 함수.", "// 단위마다 하나씩 둔다.", "// 금액 표시에만 쓴다.", ""]
    k=0
    while len(out) < n:
        k+=1; out+=[f"int round_{k}(int value) {{", f"    const int unit = {10*k};", "    return value / unit * unit;", "}",""]
    out = out[:-1]
    assert len(out) == n, (len(out), n)
    return out
t=tail(214-135-len(new_fn))
p=root/"src/service.cpp"
git_init = subprocess.run(["git","init","-q","-b","main",str(root)],check=True)
p.write_text("\n".join(pre+old_fn+t)+"\n"); git("add","-A"); git("commit","-qm","init")
p.write_text("\n".join(pre+new_fn+t)+"\n"); git("add","-A")
