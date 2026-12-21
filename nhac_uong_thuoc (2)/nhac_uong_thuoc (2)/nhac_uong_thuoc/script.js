/* MEDCARE - Ứng dụng nhắc lịch uống thuốc
   Dữ liệu demo được lưu trên localStorage của trình duyệt hiện tại. */

document.addEventListener('DOMContentLoaded', () => {
  'use strict';

  const $ = (id) => document.getElementById(id);
  const q = (selector) => document.querySelector(selector);

  const todayISO = () => {
    const d = new Date();
    return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
  };

  const esc = (value) => String(value ?? '').replace(/[&<>"']/g, c => ({
    '&':'&amp;',
    '<':'&lt;',
    '>':'&gt;',
    '"':'&quot;',
    "'":'&#39;'
  }[c]));

  const timeText = (iso) => iso
    ? new Date(iso).toLocaleTimeString('vi-VN', {
        hour:'2-digit',
        minute:'2-digit',
        second:'2-digit'
      })
    : '—';

  const dateText = (iso) => iso
    ? new Date(`${iso}T00:00:00`).toLocaleDateString('vi-VN')
    : '—';

  const readStore = (key, fallback) => {
    try {
      const v = JSON.parse(localStorage.getItem(key));
      return v ?? fallback;
    } catch {
      return fallback;
    }
  };

  const saveStore = (key, value) => {
    localStorage.setItem(key, JSON.stringify(value));
  };

  let medicines = readStore('medcare_medicines', []);

  // ==========================================
  // DANH MỤC 50 DỮ LIỆU THUỐC MẪU (OFFLINE + LỊCH)
  // ==========================================
  const SAMPLE_MEDICINES_50 = [
    { name: 'Paracetamol 500mg', active: 'Paracetamol', dose: '1 viên', time: '08:00', frequency: 'Khi sốt hoặc đau (cách 4-6 giờ)', meal: 'Sau ăn', form: 'Viên nén', manufacturer: 'Dược Hậu Giang', note: 'Hạ sốt, giảm đau nhẹ đến vừa; không dùng quá 4g/ngày.' },
    { name: 'Ibuprofen 400mg', active: 'Ibuprofen', dose: '1 viên', time: '08:30', frequency: '2 lần/ngày', meal: 'Sau ăn', form: 'Viên nén bao phim', manufacturer: 'Stada Việt Nam', note: 'Giảm đau, kháng viêm NSAID; uống sau bữa ăn để tránh kích ứng dạ dày.' },
    { name: 'Amoxicillin 500mg', active: 'Amoxicillin', dose: '1 viên', time: '07:30', frequency: '3 lần/ngày', meal: 'Sau ăn', form: 'Viên nang cứng', manufacturer: 'Imexpharm', note: 'Kháng sinh nhóm penicillin; uống đủ liệu trình theo đơn bác sĩ.' },
    { name: 'Augmentin 625mg', active: 'Amoxicillin + Acid clavulanic', dose: '1 viên', time: '08:00', frequency: '2 lần/ngày', meal: 'Trước ăn', form: 'Viên nén bao phim', manufacturer: 'GSK', note: 'Kháng sinh phổ rộng; uống ngay đầu bữa ăn để giảm rối loạn tiêu hóa.' },
    { name: 'Azithromycin 500mg', active: 'Azithromycin', dose: '1 viên', time: '09:00', frequency: '1 lần/ngày', meal: 'Trước ăn', form: 'Viên nén bao phim', manufacturer: 'Domesco', note: 'Kháng sinh nhóm macrolid; uống 1 lần mỗi ngày theo đơn.' },
    { name: 'Cefuroxim 500mg', active: 'Cefuroxime axetil', dose: '1 viên', time: '08:00', frequency: '2 lần/ngày', meal: 'Sau ăn', form: 'Viên nén bao phim', manufacturer: 'Pymepharco', note: 'Kháng sinh cephalosporin thế hệ 2; hấp thu tốt hơn khi uống sau ăn.' },
    { name: 'Cephalexin 500mg', active: 'Cephalexin', dose: '1 viên', time: '07:00', frequency: '3 lần/ngày', meal: 'Không ghi rõ', form: 'Viên nang cứng', manufacturer: 'Mekophar', note: 'Kháng sinh điều trị nhiễm khuẩn hô hấp, da, tiết niệu theo đơn.' },
    { name: 'Ciprofloxacin 500mg', active: 'Ciprofloxacin', dose: '1 viên', time: '08:30', frequency: '2 lần/ngày', meal: 'Sau ăn', form: 'Viên nén bao phim', manufacturer: 'Traphaco', note: 'Kháng sinh quinolon; tránh uống cùng sữa hoặc thuốc kháng acid.' },
    { name: 'Metronidazol 250mg', active: 'Metronidazole', dose: '2 viên', time: '08:00', frequency: '3 lần/ngày', meal: 'Sau ăn', form: 'Viên nén', manufacturer: 'Dược Hà Tây', note: 'Kháng khuẩn kỵ khí; kiêng tuyệt đối rượu bia trong thời gian dùng.' },
    { name: 'Loratadin 10mg', active: 'Loratadine', dose: '1 viên', time: '08:00', frequency: '1 lần/ngày', meal: 'Không ghi rõ', form: 'Viên nén', manufacturer: 'DHG Pharma', note: 'Thuốc kháng histamin điều trị viêm mũi dị ứng, mề đay.' },
    { name: 'Cetirizin 10mg', active: 'Cetirizine dihydrochloride', dose: '1 viên', time: '21:00', frequency: '1 lần/ngày', meal: 'Không ghi rõ', form: 'Viên nén bao phim', manufacturer: 'Stada', note: 'Giảm triệu chứng dị ứng; có thể gây buồn ngủ nhẹ ở một số người.' },
    { name: 'Fexofenadin 180mg', active: 'Fexofenadine HCl', dose: '1 viên', time: '08:00', frequency: '1 lần/ngày', meal: 'Trước ăn', form: 'Viên nén bao phim', manufacturer: 'Sanofi', note: 'Kháng histamin thế hệ mới ít gây buồn ngủ; uống với nước lọc.' },
    { name: 'Acetylcystein 200mg', active: 'Acetylcysteine', dose: '1 gói', time: '08:30', frequency: '3 lần/ngày', meal: 'Sau ăn', form: 'Thuốc cốm pha uống', manufacturer: 'Imexpharm', note: 'Tiêu chất nhầy, long đờm trong viêm phế quản cấp và mạn.' },
    { name: 'Bromhexin 8mg', active: 'Bromhexine HCl', dose: '1 viên', time: '08:00', frequency: '3 lần/ngày', meal: 'Sau ăn', form: 'Viên nén', manufacturer: 'Domesco', note: 'Hỗ trợ làm loãng đờm, dễ khạc đờm; nên uống nhiều nước.' },
    { name: 'Salbutamol 2mg', active: 'Salbutamol', dose: '1 viên', time: '08:00', frequency: '3 lần/ngày', meal: 'Không ghi rõ', form: 'Viên nén', manufacturer: 'OPV', note: 'Giãn phế quản theo chỉ định bác sĩ; có thể gây run tay nhẹ.' },
    { name: 'Omeprazol 20mg', active: 'Omeprazole', dose: '1 viên', time: '06:30', frequency: '1 lần/ngày', meal: 'Trước ăn', form: 'Viên nang bao tan trong ruột', manufacturer: 'DHG Pharma', note: 'Ức chế bơm proton giảm tiết acid dạ dày; uống trước ăn sáng 30 phút.' },
    { name: 'Esomeprazol 40mg', active: 'Esomeprazole', dose: '1 viên', time: '06:30', frequency: '1 lần/ngày', meal: 'Trước ăn', form: 'Viên nén kháng dịch vị', manufacturer: 'AstraZeneca', note: 'Điều trị trào ngược dạ dày - thực quản, loét dạ dày tá tràng.' },
    { name: 'Pantoprazol 40mg', active: 'Pantoprazole', dose: '1 viên', time: '06:45', frequency: '1 lần/ngày', meal: 'Trước ăn', form: 'Viên nén bao tan trong ruột', manufacturer: 'Pymepharco', note: 'Nuốt nguyên viên, không nhai hoặc nghiền nát trước bữa ăn.' },
    { name: 'Phosphalugel (Nhôm phosphat)', active: 'Aluminium phosphate', dose: '1 gói', time: '10:00', frequency: '2 lần/ngày', meal: 'Sau ăn', form: 'Hỗn dịch uống', manufacturer: 'Sanofi', note: 'Trung hòa acid dịch vị, giảm nóng rát thượng vị.' },
    { name: 'Domperidon 10mg', active: 'Domperidone', dose: '1 viên', time: '07:15', frequency: '3 lần/ngày', meal: 'Trước ăn', form: 'Viên nén bao phim', manufacturer: 'Stada', note: 'Hỗ trợ giảm đầy bụng, khó tiêu, buồn nôn; uống trước ăn 15-30 phút.' },
    { name: 'Berberin 100mg', active: 'Berberine chloride', dose: '2 viên', time: '08:00', frequency: '2 lần/ngày', meal: 'Sau ăn', form: 'Viên nén bao đường', manufacturer: 'Traphaco', note: 'Hỗ trợ điều trị tiêu chảy, rối loạn tiêu hóa do nhiễm khuẩn đường ruột.' },
    { name: 'Oresol 245', active: 'Glucose khan + Điện giải', dose: '1 gói pha 200ml nước', time: '09:00', frequency: 'Theo nhu cầu bù nước', meal: 'Không ghi rõ', form: 'Bột pha dung dịch uống', manufacturer: 'DHG Pharma', note: 'Bù nước và điện giải khi tiêu chảy hoặc sốt; pha đúng tỷ lệ nước.' },
    { name: 'Loperamid 2mg', active: 'Loperamide HCl', dose: '1 viên', time: '09:30', frequency: 'Theo hướng dẫn', meal: 'Không ghi rõ', form: 'Viên nang cứng', manufacturer: 'Stada', note: 'Giảm nhu động ruột trong tiêu chảy cấp không nhiễm khuẩn.' },
    { name: 'Men vi sinh Enterogermina', active: 'Bacillus clausii', dose: '1 ống', time: '08:30', frequency: '2 lần/ngày', meal: 'Không ghi rõ', form: 'Hỗn dịch uống', manufacturer: 'Sanofi', note: 'Bổ sung lợi khuẩn đường ruột; lắc đều ống trước khi uống.' },
    { name: 'Amlodipin 5mg', active: 'Amlodipine besylate', dose: '1 viên', time: '07:30', frequency: '1 lần/ngày', meal: 'Không ghi rõ', form: 'Viên nén', manufacturer: 'Pfizer / Stada', note: 'Thuốc chẹn kênh calci điều trị tăng huyết áp; uống cố định một giờ mỗi ngày.' },
    { name: 'Losartan 50mg', active: 'Losartan potassium', dose: '1 viên', time: '07:30', frequency: '1 lần/ngày', meal: 'Không ghi rõ', form: 'Viên nén bao phim', manufacturer: 'Domesco', note: 'Thuốc chẹn thụ thể angiotensin II kiểm soát huyết áp và bảo vệ thận.' },
    { name: 'Telmisartan 40mg', active: 'Telmisartan', dose: '1 viên', time: '07:30', frequency: '1 lần/ngày', meal: 'Không ghi rõ', form: 'Viên nén', manufacturer: 'Boehringer Ingelheim', note: 'Điều trị tăng huyết áp; theo dõi huyết áp định kỳ theo hẹn.' },
    { name: 'Bisoprolol 2.5mg', active: 'Bisoprolol fumarate', dose: '1 viên', time: '07:30', frequency: '1 lần/ngày', meal: 'Không ghi rõ', form: 'Viên nén bao phim', manufacturer: 'Merck', note: 'Chẹn beta chọn lọc điều trị tăng huyết áp, nhịp tim nhanh; không ngừng đột ngột.' },
    { name: 'Atorvastatin 10mg', active: 'Atorvastatin calcium', dose: '1 viên', time: '21:00', frequency: '1 lần/ngày', meal: 'Không ghi rõ', form: 'Viên nén bao phim', manufacturer: 'Stada', note: 'Hạ mỡ máu (LDL-cholesterol); có thể uống vào buổi tối.' },
    { name: 'Rosuvastatin 10mg', active: 'Rosuvastatin calcium', dose: '1 viên', time: '21:00', frequency: '1 lần/ngày', meal: 'Không ghi rõ', form: 'Viên nén bao phim', manufacturer: 'AstraZeneca', note: 'Kiểm soát rối loạn lipid máu; kết hợp chế độ ăn giảm chất béo bão hòa.' },
    { name: 'Aspirin 81mg', active: 'Acetylsalicylic acid', dose: '1 viên', time: '12:30', frequency: '1 lần/ngày', meal: 'Sau ăn', form: 'Viên nén bao tan trong ruột', manufacturer: 'Traphaco', note: 'Chống kết tập tiểu cầu liều thấp theo đơn tim mạch; uống sau bữa ăn.' },
    { name: 'Clopidogrel 75mg', active: 'Clopidogrel bisulfate', dose: '1 viên', time: '08:00', frequency: '1 lần/ngày', meal: 'Không ghi rõ', form: 'Viên nén bao phim', manufacturer: 'Sanofi', note: 'Ngăn ngừa huyết khối theo chỉ định bác sĩ tim mạch.' },
    { name: 'Metformin 500mg', active: 'Metformin HCl', dose: '1 viên', time: '07:30', frequency: '2 lần/ngày', meal: 'Cùng bữa ăn', form: 'Viên nén bao phim', manufacturer: 'Stada', note: 'Kiểm soát đường huyết đái tháo đường type 2; uống ngay trong hoặc sau ăn.' },
    { name: 'Glimepirid 2mg', active: 'Glimepiride', dose: '1 viên', time: '07:00', frequency: '1 lần/ngày', meal: 'Trước ăn', form: 'Viên nén', manufacturer: 'Sanofi', note: 'Hạ đường huyết; uống ngay trước bữa ăn sáng để tránh hạ đường huyết.' },
    { name: 'Gliclazid 30mg MR', active: 'Gliclazide', dose: '1 viên', time: '07:00', frequency: '1 lần/ngày', meal: 'Cùng bữa ăn', form: 'Viên nén phóng thích kéo dài', manufacturer: 'Servier', note: 'Nuốt nguyên viên vào bữa sáng, không bẻ hoặc nhai viên thuốc.' },
    { name: 'Vitamin C 500mg', active: 'Ascorbic acid', dose: '1 viên', time: '09:00', frequency: '1 lần/ngày', meal: 'Sau ăn', form: 'Viên nén sủi / bao phim', manufacturer: 'DHG Pharma', note: 'Bổ sung vitamin C tăng sức đề kháng; nên uống vào buổi sáng hoặc trưa.' },
    { name: 'Vitamin D3 1000 IU', active: 'Cholecalciferol', dose: '1 viên', time: '08:30', frequency: '1 lần/ngày', meal: 'Sau ăn', form: 'Viên nang mềm', manufacturer: 'Doppelherz', note: 'Hỗ trợ hấp thu calci và sức khỏe xương; uống sau bữa ăn có chất béo.' },
    { name: 'Calci D3 (Calcium + Vit D3)', active: 'Calcium carbonate + Cholecalciferol', dose: '1 viên', time: '08:30', frequency: '1 lần/ngày', meal: 'Sau ăn', form: 'Viên nén bao phim', manufacturer: 'Traphaco', note: 'Bổ sung calci; nên uống buổi sáng với nhiều nước, cách xa sắt 2 giờ.' },
    { name: 'Sắt Ferrovit (Sắt + Acid Folic)', active: 'Ferrous fumarate + Folic acid + B12', dose: '1 viên', time: '09:30', frequency: '1 lần/ngày', meal: 'Sau ăn', form: 'Viên nang mềm', manufacturer: 'Mega Lifesciences', note: 'Phòng và hỗ trợ thiếu máu thiếu sắt; tránh uống cùng trà, cà phê hoặc calci.' },
    { name: 'Magie B6', active: 'Magnesium lactate + Pyridoxine', dose: '1 viên', time: '20:30', frequency: '2 lần/ngày', meal: 'Sau ăn', form: 'Viên nén bao phim', manufacturer: 'Sanofi', note: 'Bổ sung magie và vitamin B6 hỗ trợ thần kinh, giảm mệt mỏi, chuột rút.' },
    { name: 'Vitamin B1 - B6 - B12 (Neurobion)', active: 'Thiamine + Pyridoxine + Cyanocobalamin', dose: '1 viên', time: '08:00', frequency: '1 lần/ngày', meal: 'Sau ăn', form: 'Viên nén bao đường', manufacturer: 'Merck', note: 'Bổ sung vitamin nhóm B hỗ trợ chức năng thần kinh ngoại biên.' },
    { name: 'Kẽm Gluconat 70mg', active: 'Zinc gluconate', dose: '1 viên', time: '09:00', frequency: '1 lần/ngày', meal: 'Sau ăn', form: 'Viên nén', manufacturer: 'DHG Pharma', note: 'Bổ sung kẽm hỗ trợ miễn dịch; uống sau ăn để tránh buồn nôn.' },
    { name: 'Omega-3 Fish Oil 1000mg', active: 'EPA + DHA', dose: '1 viên', time: '12:30', frequency: '1 lần/ngày', meal: 'Cùng bữa ăn', form: 'Viên nang mềm', manufacturer: 'Nature Made', note: 'Hỗ trợ sức khỏe tim mạch và thị lực; uống ngay trong bữa ăn.' },
    { name: 'Meloxicam 7.5mg', active: 'Meloxicam', dose: '1 viên', time: '08:30', frequency: '1 lần/ngày', meal: 'Sau ăn', form: 'Viên nén', manufacturer: 'Stada', note: 'Giảm đau kháng viêm xương khớp theo đơn; uống no sau bữa ăn.' },
    { name: 'Celecoxib 200mg', active: 'Celecoxib', dose: '1 viên', time: '08:30', frequency: '1 lần/ngày', meal: 'Sau ăn', form: 'Viên nang cứng', manufacturer: 'Pfizer', note: 'Kháng viêm giảm đau khớp chọn lọc COX-2; dùng theo chỉ định bác sĩ.' },
    { name: 'Glucosamin 1500mg', active: 'Glucosamine sulfate', dose: '1 viên', time: '12:30', frequency: '1 lần/ngày', meal: 'Cùng bữa ăn', form: 'Viên nén bao phim', manufacturer: 'Orihiro / DHG', note: 'Hỗ trợ sụn khớp và vận động; nên dùng đều đặn trong bữa ăn.' },
    { name: 'Hoạt huyết dưỡng não Cebraton', active: 'Cao bạch quả + Đinh lăng', dose: '1 viên', time: '08:00', frequency: '2 lần/ngày', meal: 'Sau ăn', form: 'Viên nang mềm', manufacturer: 'Traphaco', note: 'Hỗ trợ tuần hoàn máu não, cải thiện trí nhớ, giảm hoa mắt chóng mặt.' },
    { name: 'Betahistin 16mg', active: 'Betahistine dihydrochloride', dose: '1 viên', time: '08:00', frequency: '2 lần/ngày', meal: 'Sau ăn', form: 'Viên nén', manufacturer: 'Abbott', note: 'Hỗ trợ giảm chóng mặt, ù tai do rối loạn tiền đình theo đơn.' },
    { name: 'Nước mắt nhân tạo Systane Ultra', active: 'Polyethylene glycol + Propylene glycol', dose: '1-2 giọt mỗi mắt', time: '10:00', frequency: '3 lần/ngày', meal: 'Không ghi rõ', form: 'Dung dịch nhỏ mắt', manufacturer: 'Alcon', note: 'Làm dịu khô mắt, mỏi mắt; đậy kín nắp sau khi nhỏ.' },
    { name: 'Nước muối sinh lý NaCl 0.9%', active: 'Natri clorid 0.9%', dose: '2-3 giọt / lần rửa', time: '20:00', frequency: '2 lần/ngày', meal: 'Không ghi rõ', form: 'Dung dịch nhỏ mũi / mắt', manufacturer: 'Pharmedic', note: 'Vệ sinh mũi họng hằng ngày, làm sạch bụi bẩn và dịch nhầy.' }
  ];

  function buildInitialMedicinesFrom50() {
    const start = todayISO();
    return SAMPLE_MEDICINES_50.map((item, idx) => ({
      id: `med_sample_${idx + 1}`,
      name: item.name,
      dose: item.dose,
      time: item.time,
      frequency: item.frequency,
      advance: 5,
      startDate: start,
      endDate: '',
      meal: item.meal,
      note: item.note
    }));
  }

  // Không tự thêm thuốc mẫu vào lịch. Người dùng tự thêm thuốc mình đang sử dụng.
  // Dọn các thuốc mẫu đã được phiên bản cũ tự nạp, không đụng tới thuốc người dùng tự thêm.
let doseLogs = readStore('medcare_dose_logs', []);
  const validMedIds = new Set(medicines.map(m => String(m.id)));
  const beforeCount = doseLogs.length;
  medicines = medicines.filter(m => !String(m.id || '').startsWith('med_sample_'));
  const activeMedIds = new Set(medicines.map(m => String(m.id)));
  doseLogs = doseLogs.filter(log => activeMedIds.has(String(log.medicineId)));
  if (doseLogs.length !== beforeCount || activeMedIds.size !== validMedIds.size) {
    saveStore('medcare_medicines', medicines);
    saveStore('medcare_dose_logs', doseLogs);
  }
  let healthNotes = readStore('medcare_health_notes', []);
  let inventory = readStore('medcare_inventory', {});
  let profile = readStore('medcare_profile', {
    name:'Người dùng', role:'Hồ sơ cá nhân', birth:'', gender:'', blood:'',
    phone:'', emergency:'', allergies:'', conditions:''
  });
  function profileKey(base) {
    const slug = (profile.name || 'default')
      .toLowerCase()
      .normalize('NFD')
      .replace(/[\u0300-\u036f]/g, '')
      .replace(/[^a-z0-9]+/g, '_')
      .replace(/^_|_$/g, '') || 'default';
    return `${base}_${slug}`;
  }

  function loadDataForCurrentProfile() {
    medicines = readStore(profileKey('medcare_medicines'), []);
    doseLogs = readStore(profileKey('medcare_dose_logs'), []);
    healthNotes = readStore(profileKey('medcare_health_notes'), []);
    inventory = readStore(profileKey('medcare_inventory'), {});
    medicalHistory = readStore(profileKey('medcare_medical_history'), []);
    healthReminders = readStore(profileKey('medcare_health_reminders'), []);
    measurements = readStore(profileKey('medcare_measurements'), []);
  }
  let medicalHistory = readStore('medcare_medical_history', []);

  let selectedDate = todayISO();
  let calendarMonth = new Date();
  calendarMonth.setDate(1);
  let activeAlarmLogIds = [];
  let alarmTimer = null;
  let audioContext = null;
  let cameraStream = null;
  let ocrCandidates = [];
  let apiQuery = '';
  let apiSkip = 0;
  let apiTotal = 0;
  let apiBusy = false;

  function persistAll() {
    saveStore('medcare_medicines', medicines);
    saveStore('medcare_dose_logs', doseLogs);
    saveStore('medcare_health_notes', healthNotes);
    saveStore('medcare_inventory', inventory);
    saveStore('medcare_profile', profile);
    saveStore('medcare_medical_history', medicalHistory);
  }

  // ==========================================
  // 1. THÔNG BÁO VÀ MODAL
  // ==========================================

  function notify(title, html) {
    $('noticeTitle').textContent = title;
    $('noticeBody').innerHTML = html;
    $('noticeModal').classList.remove('hidden');
  }

  function closeModal(id) {
    $(id)?.classList.add('hidden');
  }

  document.querySelectorAll('[data-close]').forEach(btn => {
    btn.addEventListener('click', () => {
      closeModal(btn.dataset.close);
    });
  });

  $('noticeClose').addEventListener('click', () => {
    if (activeAlarmLogIds.length) return;
    closeModal('noticeModal');
  });

  $('noticeOk').addEventListener('click', () => {
    if (activeAlarmLogIds.length) return;
    closeModal('noticeModal');
  });

  // ==========================================
  // 2. ĐIỀU HƯỚNG MENU
  // ==========================================

  document.querySelectorAll('.nav-item').forEach(btn => {
    btn.addEventListener('click', () => {
      document.querySelectorAll('.nav-item').forEach(x => {
        x.classList.toggle('active', x === btn);
      });

      document.querySelectorAll('.tab-panel').forEach(x => {
        x.classList.toggle('active', x.id === btn.dataset.tab);
      });

      if (btn.dataset.tab === 'reportTab') {
        renderReport();
      }
    });
  });

  // ==========================================
  // 3. HỒ SƠ CÁ NHÂN
  // ==========================================

  function renderMedicalHistory() {
    const list = $('medicalHistoryList');
    if (!list) return;
    list.innerHTML = medicalHistory.length ? medicalHistory.slice().sort((a,b) => b.date.localeCompare(a.date)).map(item => `
      <article class="history-card">
        <div><b>${esc(dateText(item.date))}</b><span>${esc(item.place || 'Cơ sở khám chưa ghi')}</span></div>
        <p>${esc(item.content)}</p>
        ${item.treatment ? `<small>Điều trị / ghi chú: ${esc(item.treatment)}</small>` : ''}
        <button type="button" class="text-danger" data-delete-history="${esc(item.id)}">Xóa</button>
      </article>`).join('') : '<p class="muted small">Chưa có thông tin khám bệnh được lưu.</p>';
  }

  function renderProfileMedicines() {
    const list = $('profileMedicineList');
    if (!list) return;
    const active = medicines.filter(m => medicineActiveOn(m, todayISO()));
    list.innerHTML = active.length ? active.map(m => `
      <div class="profile-med-row"><b>${esc(m.name)}</b><span>${esc(m.dose || 'Chưa ghi liều')} · ${esc(m.time || 'Chưa đặt giờ')}</span></div>`).join('') : '<p class="muted small">Hiện chưa có thuốc nào đang trong thời gian sử dụng.</p>';
  }

  function renderProfile() {
    $('profileName').textContent = profile.name;
    $('profileRole').textContent = profile.role || 'Hồ sơ cá nhân';
    $('welcomeName').textContent = profile.name;
    $('reportUser').textContent = profile.name;
    renderMedicalHistory();
    renderProfileMedicines();
  }

  $('editProfileBtn').addEventListener('click', () => {
    $('profileInput').value = profile.name || '';
    $('profileBirth').value = profile.birth || '';
    $('profileGender').value = profile.gender || '';
    $('profileBlood').value = profile.blood || '';
    $('profilePhone').value = profile.phone || '';
    $('profileEmergency').value = profile.emergency || '';
    $('profileAllergies').value = profile.allergies || '';
    $('profileConditions').value = profile.conditions || '';
    $('historyDate').value = todayISO();
    renderProfileMedicines();
    renderMedicalHistory();
    $('profileModal').classList.remove('hidden');
  });

  $('profileForm').addEventListener('submit', e => {
    e.preventDefault();
    const newName = $('profileInput').value.trim() || 'Người dùng';
    const isNameChanged = newName !== profile.name;

    profile = {
      ...profile,
      name: newName,
      role: 'Hồ sơ cá nhân',
      birth: $('profileBirth').value,
      gender: $('profileGender').value,
      blood: $('profileBlood').value.trim(),
      phone: $('profilePhone').value.trim(),
      emergency: $('profileEmergency').value.trim(),
      allergies: $('profileAllergies').value.trim(),
      conditions: $('profileConditions').value.trim()
    };

    saveStore('medcare_profile', profile);

    if (isNameChanged) {
      loadDataForCurrentProfile();
      activeAlarmLogIds = [];
      if (alarmTimer) { clearInterval(alarmTimer); alarmTimer = null; }
    }

    renderProfile();
    renderSchedule();
    renderReport();
    renderHealthReminders();
    renderMeasurements();
    notify('Đã lưu hồ sơ', `Đang hiển thị lịch và dữ liệu của hồ sơ <b>${esc(profile.name)}</b>.`);
  });
  $('medicalHistoryForm').addEventListener('submit', e => {
    e.preventDefault();
    medicalHistory.push({
      id: `history_${Date.now()}`,
      date: $('historyDate').value,
      place: $('historyPlace').value.trim(),
      content: $('historyContent').value.trim(),
      treatment: $('historyTreatment').value.trim()
    });
    persistAll();
    $('historyPlace').value = '';
    $('historyContent').value = '';
    $('historyTreatment').value = '';
    renderMedicalHistory();
  });

  $('medicalHistoryList').addEventListener('click', e => {
    const btn = e.target.closest('[data-delete-history]');
    if (!btn) return;
    medicalHistory = medicalHistory.filter(item => item.id !== btn.dataset.deleteHistory);
    persistAll();
    renderMedicalHistory();
  });

  // ==========================================
  // 4. ĐỒNG HỒ
  // ==========================================

  function updateClock() {
    $('clock').textContent = new Date().toLocaleTimeString('vi-VN');
    checkAlarms();
    checkHealthReminders();
  }

  setInterval(updateClock, 1000);

  // ==========================================
  // 5. QUẢN LÝ LỊCH UỐNG THUỐC
  // ==========================================

  function medicineActiveOn(med, date) {
    return date >= med.startDate &&
      (!med.endDate || date <= med.endDate);
  }

  function logId(medId, date) {
    return `${medId}_${date}`;
  }

  // Tạo bản ghi liều thuốc cho ngày được chọn
  function ensureLogsForDate(date) {
    medicines
      .filter(m => medicineActiveOn(m, date))
      .forEach(m => {
        const id = logId(m.id, date);

        if (!doseLogs.some(log => log.id === id)) {
          doseLogs.push({
            id,
            medicineId: m.id,
            medicineName: m.name,
            dose: m.dose,
            date,
            scheduledTime: m.time,
            reminderAt: null,
            takenAt: null,
            status: 'pending',
            note: m.note || ''
          });
        }
      });

    persistAll();
  }

  function getLogsForDate(date) {
    ensureLogsForDate(date);

    return doseLogs
      .filter(log => log.date === date)
      .sort((a,b) => a.scheduledTime.localeCompare(b.scheduledTime));
  }

  function statusLabel(status) {
    return ({
      done:'Đã uống đúng giờ',
      late:'Đã uống trễ',
      missed:'Bỏ lỡ',
      skipped:'Đã bỏ qua',
      pending:'Chưa xác nhận'
    })[status] || status;
  }

  // Hiển thị lịch tháng (chỉ phục vụ giao diện chọn ngày)
  function renderMedicineCalendar() {
    const host = $('medicineCalendar');
    if (!host) return;
    const year = calendarMonth.getFullYear();
    const month = calendarMonth.getMonth();
    $('calendarMonthLabel').textContent = `Tháng ${month + 1}/${year}`;
    const firstDay = new Date(year, month, 1);
    const offset = (firstDay.getDay() + 6) % 7; // Tuần bắt đầu từ thứ Hai
    const start = new Date(year, month, 1 - offset);
    const today = todayISO();
    const weekdays = ['T2','T3','T4','T5','T6','T7','CN'];
    let html = weekdays.map(day => `<div class="calendar-weekday">${day}</div>`).join('');
    for (let i = 0; i < 42; i++) {
      const date = new Date(start);
      date.setDate(start.getDate() + i);
      const iso = `${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,'0')}-${String(date.getDate()).padStart(2,'0')}`;
      const inMonth = date.getMonth() === month;
      const activeMeds = medicines.filter(m => medicineActiveOn(m, iso));
      const logs = doseLogs.filter(log => log.date === iso);
      const hasSchedule = activeMeds.length > 0 || logs.length > 0;
      const completed = hasSchedule && (logs.length >= activeMeds.length) && logs.length > 0 && logs.every(log => ['done','late','skipped'].includes(log.status));
      const classes = ['calendar-day', inMonth ? '' : 'outside-month', iso === selectedDate ? 'selected' : '', iso === today ? 'is-today' : ''].filter(Boolean).join(' ');
      const dot = completed ? '<i class="calendar-day-dot completed"></i>' : hasSchedule ? '<i class="calendar-day-dot scheduled"></i>' : '';
      html += `<button type="button" class="${classes}" data-calendar-date="${iso}" aria-label="Chọn ngày ${iso}"><span>${date.getDate()}</span>${dot}</button>`;
    }
    host.innerHTML = html;
  }

  // Hiển thị danh sách thuốc
  function renderSchedule() {
    renderMedicineCalendar();
    const logs = getLogsForDate(selectedDate);

    $('dailyCount').textContent = `${logs.length} liều`;

    if (!logs.length) {
      $('todayDoseList').innerHTML = `
        <div class="empty">
          Không có lịch uống thuốc trong ngày này.
          Hãy thêm thuốc để tạo lịch.
        </div>
      `;
    } else {
      $('todayDoseList').innerHTML = logs.map(log => {
        const med = medicines.find(m => m.id === log.medicineId);
        const status = log.status;

        return `
          <article class="dose-card ${status}">
            <div class="dose-top">
              <div>
                <h4>${esc(log.medicineName)} · ${esc(log.dose)}</h4>
                <div class="dose-meta">
                  Giờ uống: <b>${esc(log.scheduledTime)}</b>
                  · ${esc(med?.meal || 'Không ghi rõ')}<br>
                  ${esc(med?.frequency || 'Theo lịch')}
                  · ${esc(log.note || med?.note || '')}
                </div>
              </div>

              <span class="tag ${status}">
                ${esc(statusLabel(status))}
              </span>
            </div>

            <div class="dose-actions">
              ${
                status === 'pending'
                  ? `
                    <button class="mini-btn"
                      data-action="taken" data-id="${esc(log.id)}">
                      Xác nhận đã uống
                    </button>
                    <button class="mini-btn"
                      data-action="skip" data-id="${esc(log.id)}">
                      Bỏ qua liều
                    </button>
                  `
                  : `
                    <button class="mini-btn"
                      data-action="undo" data-id="${esc(log.id)}">
                      Hoàn tác
                    </button>
                  `
              }

              <button class="mini-btn"
                data-action="edit" data-med="${esc(log.medicineId)}">
                Sửa thuốc
              </button>

              <button class="mini-btn danger"
                data-action="delete" data-med="${esc(log.medicineId)}">
                Xóa thuốc
              </button>
            </div>
          </article>
        `;
      }).join('');
    }

    const done = logs.filter(x =>
      x.status === 'done' || x.status === 'late'
    ).length;

    const pct = logs.length
      ? Math.round(done / logs.length * 100)
      : 0;

    $('todayProgressText').textContent = `${pct}%`;
    $('todayProgressCount').textContent =
      `${done}/${logs.length} liều đã xác nhận`;

    $('todayProgressBar').style.width = `${pct}%`;
  }

  // Mở form thêm hoặc sửa thuốc
  function openMedicineModal(med = null) {
    $('medicineForm').reset();

    $('medicineId').value = med?.id || '';
    $('medicineModalTitle').textContent =
      med ? 'Chỉnh sửa thuốc' : 'Thêm thuốc vào lịch';

    $('medicineName').value = med?.name || '';
    $('medicineDose').value = med?.dose || '';
    $('medicineTime').value = med?.time || '08:00';
    $('medicineFrequency').value = med?.frequency || '1 lần/ngày';
    $('medicineAdvance').value = String(med?.advance ?? 5);
    $('medicineStart').value = med?.startDate || todayISO();
    $('medicineEnd').value = med?.endDate || '';
    $('medicineMeal').value = med?.meal || 'Không ghi rõ';
    $('medicineNote').value = med?.note || '';

    $('medicineModal').classList.remove('hidden');
  }

  $('addMedicineTop').addEventListener('click', () => {
    openMedicineModal();
  });


  // Không có thao tác nạp thuốc mẫu vào lịch; danh sách thuốc do người dùng tự quản lý.


  // Lưu thuốc
  $('medicineForm').addEventListener('submit', e => {
    e.preventDefault();

    const id = $('medicineId').value || `med_${Date.now()}`;

    const med = {
      id,
      name: $('medicineName').value.trim(),
      dose: $('medicineDose').value.trim(),
      time: $('medicineTime').value,
      frequency: $('medicineFrequency').value.trim(),
      advance: Number($('medicineAdvance').value),
      startDate: $('medicineStart').value,
      endDate: $('medicineEnd').value,
      meal: $('medicineMeal').value,
      note: $('medicineNote').value.trim()
    };

    if (med.endDate && med.endDate < med.startDate) {
      notify(
        'Ngày chưa hợp lệ',
        'Ngày kết thúc không được trước ngày bắt đầu.'
      );
      return;
    }

    const index = medicines.findIndex(x => x.id === id);

    if (index >= 0) {
      medicines[index] = med;
    } else {
      medicines.push(med);
    }

    // Cập nhật thông tin các liều chưa xác nhận.
    doseLogs
      .filter(x => x.medicineId === id && x.status === 'pending')
      .forEach(x => {
        x.medicineName = med.name;
        x.dose = med.dose;
        x.scheduledTime = med.time;
        x.note = med.note;
      });

    persistAll();
    closeModal('medicineModal');
    renderSchedule();
    renderReport();
  });

  // Xử lý nút trong danh sách thuốc
  $('todayDoseList').addEventListener('click', e => {
    const btn = e.target.closest('[data-action]');
    if (!btn) return;

    const action = btn.dataset.action;
    const id = btn.dataset.id;
    const medId = btn.dataset.med;

    if (action === 'taken') confirmDose(id);

    if (action === 'skip') {
      updateDoseStatus(id, 'skipped');
    }

    if (action === 'undo') {
      updateDoseStatus(id, 'pending');
    }

    if (action === 'edit') {
      const med = medicines.find(x => x.id === medId);
      if (med) openMedicineModal(med);
    }

    if (action === 'delete') {
      const med = medicines.find(x => x.id === medId);
      if (!med) return;

      if (confirm(`Xóa thuốc ${med.name}? Thuốc sẽ bị xóa khỏi lịch và không nhắc lại nữa.`)) {
        medicines = medicines.filter(x => String(x.id) !== String(medId));
        // Xóa cả các liều của thuốc này để chúng không còn xuất hiện trong lịch/ngày khác
        // và không bị bộ kiểm tra chuông tiếp tục nhắc. Dữ liệu thuốc khác không bị ảnh hưởng.
        doseLogs = doseLogs.filter(x => String(x.medicineId) !== String(medId));
        activeAlarmLogIds = activeAlarmLogIds.filter(logId => !String(logId).startsWith(`${medId}_`));
        if (!activeAlarmLogIds.length && alarmTimer) {
          clearInterval(alarmTimer);
          alarmTimer = null;
        }
        persistAll();
        renderSchedule();
        renderReport();
        renderProfileMedicines();
      }
    }
  });

  $('medicineCalendar').addEventListener('click', e => {
    const day = e.target.closest('[data-calendar-date]');
    if (!day) return;
    selectedDate = day.dataset.calendarDate;
    renderSchedule();
  });

  $('calendarPrev').addEventListener('click', () => {
    calendarMonth.setMonth(calendarMonth.getMonth() - 1);
    renderMedicineCalendar();
  });

  $('calendarNext').addEventListener('click', () => {
    calendarMonth.setMonth(calendarMonth.getMonth() + 1);
    renderMedicineCalendar();
  });

  function updateDoseStatus(id, status) {
    const log = doseLogs.find(x => x.id === id);
    if (!log) return;

    log.status = status;

    if (status === 'pending') {
      log.takenAt = null;
    }

    persistAll();
    renderSchedule();
    renderReport();
  }

  // Xác nhận đã uống thuốc
  function confirmDose(id) {
    const log = doseLogs.find(x => x.id === id);
    if (!log) return;

    log.takenAt = new Date().toISOString();

    const scheduled = new Date(
      `${log.date}T${log.scheduledTime}:00`
    );

    const delay = (new Date(log.takenAt) - scheduled) / 60000;

    log.status = delay > 15 ? 'late' : 'done';

    const med = medicines.find(x => x.id === log.medicineId);

    if (med && inventory[med.id]) {
      inventory[med.id].remaining = Math.max(
        0,
        Number(inventory[med.id].remaining) - 1
      );
    }

    persistAll();

    if (activeAlarmLogIds.includes(id)) {
      activeAlarmLogIds = activeAlarmLogIds.filter(x => x !== id);

      if (!activeAlarmLogIds.length) {
        stopAlarm();
      }
    }

    closeModal('noticeModal');
    renderSchedule();
    renderReport();
  }

  // ==========================================
  // 6. ÂM THANH BÁO THỨC
  // ==========================================

  async function ensureAudio() {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;

    if (!AudioCtx) {
      throw new Error('Trình duyệt không hỗ trợ âm thanh.');
    }

    if (!audioContext || audioContext.state === 'closed') {
      audioContext = new AudioCtx();
    }

    if (audioContext.state === 'suspended') {
      await audioContext.resume();
    }
  }

  function beepPattern() {
    if (!audioContext || !activeAlarmLogIds.length) return;

    const base = audioContext.currentTime;

    [0, .32, .7].forEach((offset, i) => {
      const osc = audioContext.createOscillator();
      const gain = audioContext.createGain();

      osc.type = 'sine';
      osc.frequency.value = i === 2 ? 1000 : 800;

      gain.gain.setValueAtTime(.0001, base + offset);
      gain.gain.exponentialRampToValueAtTime(.22, base + offset + .02);
      gain.gain.exponentialRampToValueAtTime(.0001, base + offset + .2);

      osc.connect(gain);
      gain.connect(audioContext.destination);

      osc.start(base + offset);
      osc.stop(base + offset + .22);
    });
  }

  async function startAlarm(logs, test = false) {
    try {
      await ensureAudio();

      activeAlarmLogIds = test
        ? ['__test__']
        : logs.map(x => x.id);

      if (alarmTimer) clearInterval(alarmTimer);

      beepPattern();
      alarmTimer = setInterval(beepPattern, 1400);

      if (!test) {
        const items = logs.map(x => `
          <p>
            <b>${esc(x.medicineName)}</b>
            · ${esc(x.dose)}
            · ${esc(x.scheduledTime)}
          </p>
        `).join('');

        $('noticeTitle').textContent = '🔔 Đến giờ uống thuốc';

        $('noticeBody').innerHTML = `
          ${items}
          <p>Chuông sẽ tiếp tục kêu cho đến khi bạn xác nhận từng liều đã uống.</p>
        `;

        $('noticeActions').innerHTML = `
          <button class="btn primary" id="confirmAllAlarm">
            Xác nhận các liều đã uống
          </button>
          <button class="btn secondary" id="closeAlarmInfo">
            Đóng cửa sổ
          </button>
        `;

        $('noticeModal').classList.remove('hidden');

        $('confirmAllAlarm').addEventListener('click', () => {
          [...activeAlarmLogIds]
            .filter(x => x !== '__test__')
            .forEach(confirmDose);

          activeAlarmLogIds = [];
          stopAlarm();
          closeModal('noticeModal');
        });

        $('closeAlarmInfo').addEventListener('click', () => {
          closeModal('noticeModal');
        });

        if ('Notification' in window &&
            Notification.permission === 'granted') {
          new Notification('Đến giờ uống thuốc', {
            body: logs.map(x => x.medicineName).join(', ')
          });
        }
      }
    } catch (err) {
      notify(
        'Không phát được chuông',
        esc(err.message) +
        ' Hãy tương tác với trang trước và kiểm tra âm lượng trình duyệt.'
      );
    }
  }

  function stopAlarm() {
    activeAlarmLogIds = [];

    if (alarmTimer) clearInterval(alarmTimer);
    alarmTimer = null;

    if (audioContext && audioContext.state !== 'closed') {
      audioContext.close().catch(() => {});
    }

    audioContext = null;

    $('noticeActions').innerHTML = `
      <button class="btn primary" id="noticeOk">Đóng</button>
    `;

    $('noticeOk').addEventListener('click', () => {
      closeModal('noticeModal');
    });
  }

  // Nút thử chuông
  $('testAlarmBtn').addEventListener('click', async () => {
    if (activeAlarmLogIds.length) {
      stopAlarm();
      closeModal('noticeModal');
      return;
    }

    await startAlarm([], true);

    if (activeAlarmLogIds.length) {
      notify(
        'Đang thử chuông',
        'Chuông thử đang phát. Nhấn nút chuông trên thanh trên cùng để dừng.'
      );
    }
  });

  // Kiểm tra giờ nhắc thuốc
  // Kiểm tra giờ nhắc thuốc
  function checkAlarms() {
    const now = new Date();
    const date = todayISO();
    const logs = getLogsForDate(date);
    const due = [];
    let changed = false;

    logs.forEach(log => {
      if (log.status !== 'pending') return;

      const med = medicines.find(x => String(x.id) === String(log.medicineId));
      if (!med) return;

      const reminder = new Date(`${date}T${log.scheduledTime}:00`);
      reminder.setMinutes(reminder.getMinutes() - Number(med.advance || 0));

      const scheduled = new Date(`${date}T${log.scheduledTime}:00`);
      const missedTime = new Date(scheduled.getTime() + 30 * 60000);

      // Chỉ báo chuông đúng giờ (trong vòng 60 giây kể từ thời điểm nhắc)
      const diffMs = now.getTime() - reminder.getTime();
      if (!log.reminderAt && diffMs >= 0 && diffMs < 60000) {
        log.reminderAt = new Date().toISOString();
        due.push(log);
        changed = true;
      }

      if (now > missedTime && !log.takenAt) {
        log.status = 'missed';
        changed = true;
      }
    });

    if (due.length) {
      persistAll();
      startAlarm(due);
      if (selectedDate === date) renderSchedule();
    } else if (changed) {
      persistAll();
      if (selectedDate === date) renderSchedule();
    }
  }

  // ==========================================
  // 7. BÁO CÁO TIẾN TRÌNH
  // ==========================================

  function getReportLogs() {
    const period = $('reportPeriod').value;
    const filter = $('reportMedicineFilter').value;

    const now = new Date();
    let start = new Date(now);
    start.setHours(0, 0, 0, 0);

    if (period === 'week') {
      start.setDate(start.getDate() - 6);
    }

    if (period === 'month') {
      start.setDate(start.getDate() - 29);
    }

    if (period === 'all') {
      start = new Date(0);
    }

    return doseLogs
      .filter(log => {
        const d = new Date(`${log.date}T00:00:00`);

        return d >= start &&
          d <= now &&
          (filter === 'all' || log.medicineId === filter);
      })
      .sort((a,b) =>
        `${b.date} ${b.scheduledTime}`.localeCompare(
          `${a.date} ${a.scheduledTime}`
        )
      );
  }

  // Cập nhật danh sách chọn thuốc trong báo cáo
  function updateReportSelects() {
    const opts = medicines.map(m =>
      `<option value="${esc(m.id)}">${esc(m.name)}</option>`
    ).join('');

    const filter = $('reportMedicineFilter');
    const inv = $('inventoryMedicine');
    const health = $('healthMedicine');

    const old = filter.value;

    filter.innerHTML =
      '<option value="all">Tất cả thuốc</option>' + opts;

    if ([...filter.options].some(x => x.value === old)) {
      filter.value = old;
    }

    inv.innerHTML = '<option value="">Chọn thuốc</option>' + opts;

    health.innerHTML =
      '<option value="">Không xác định / Không liên quan</option>' + opts;
  }

  function renderReport() {
    updateReportSelects();

    const logs = getReportLogs();

    const count = status =>
      logs.filter(x => x.status === status).length;

    const done = count('done');
    const late = count('late');
    const missed = count('missed');
    const skipped = count('skipped');
    const pending = count('pending');

    const total = logs.length;
    const confirmed = done + late;

    const percent = total
      ? Math.round(confirmed / total * 100)
      : 0;

    $('reportUser').textContent = profile.name;

    $('reportRange').textContent = ({
      day:'Hôm nay',
      week:'7 ngày gần nhất',
      month:'30 ngày gần nhất',
      all:'Toàn bộ liệu trình'
    })[$('reportPeriod').value];

    $('reportMedicineCount').textContent = medicines.length;
    $('reportTotal').textContent = total;

    // KPI
    $('kpiTaken').textContent = done;
    $('kpiLate').textContent = late;
    $('kpiMissed').textContent = missed;
    $('kpiPending').textContent = pending;
    $('kpiSkipped').textContent = skipped;
    $('kpiAll').textContent = total;

    $('adherencePercent').textContent = `${percent}%`;
    $('adherenceBar').style.width = `${percent}%`;
    $('kpiStreak').textContent = `${calculateStreak()} ngày`;

    // Bảng thông tin đơn thuốc
    $('prescriptionTable').innerHTML = medicines.length
      ? medicines.map(m => `
          <tr>
            <td>${esc(m.name)}</td>
            <td>${esc(m.dose)}</td>
            <td>${esc(m.frequency)}</td>
            <td>${esc(m.time)} · ${esc(m.meal)}</td>
            <td>
              ${dateText(m.startDate)} –
              ${m.endDate ? dateText(m.endDate) : 'Chưa đặt'}
            </td>
          </tr>
        `).join('')
      : '<tr><td colspan="5">Chưa có dữ liệu đơn thuốc.</td></tr>';

    // Lịch sử từng liều
    $('historyTable').innerHTML = logs.length
      ? logs.map(l => `
          <tr>
            <td>${dateText(l.date)}</td>
            <td>${esc(l.medicineName)}</td>
            <td>${esc(l.dose)}</td>
            <td>${timeText(l.reminderAt)}</td>
            <td>${timeText(l.takenAt)}</td>
            <td>
              <span class="tag ${l.status}">
                ${esc(statusLabel(l.status))}
              </span>
            </td>
          </tr>
        `).join('')
      : '<tr><td colspan="6">Chưa có lịch sử. Lịch sử sẽ được tạo khi có liều theo dõi.</td></tr>';

    // Phân tích theo thuốc
    const stats = {};

    logs.forEach(l => {
      const s = stats[l.medicineName] ||= {
        total:0,
        done:0,
        late:0,
        missed:0
      };

      s.total++;

      if (l.status === 'done') s.done++;
      if (l.status === 'late') s.late++;
      if (l.status === 'missed') s.missed++;
    });

    const entries = Object.entries(stats);

    $('medicineAnalysis').innerHTML = entries.length
      ? entries.map(([name,s]) => `
          <tr>
            <td>${esc(name)}</td>
            <td>${s.total}</td>
            <td>${s.done}</td>
            <td>${s.late}</td>
            <td>${s.missed}</td>
          </tr>
        `).join('')
      : '<tr><td colspan="5">Chưa có dữ liệu phân tích.</td></tr>';

    // Cảnh báo
    const alerts = [];

    Object.entries(stats).forEach(([name,s]) => {
      if (s.missed >= 2) {
        alerts.push(`
          <div class="alert danger">
            Thuốc <b>${esc(name)}</b> có ${s.missed}
            liều bỏ lỡ trong kỳ báo cáo.
          </div>
        `);
      }

      if (s.late >= 3) {
        alerts.push(`
          <div class="alert">
            Thuốc <b>${esc(name)}</b> có ${s.late}
            lần xác nhận uống trễ.
          </div>
        `);
      }
    });

    medicines.forEach(m => {
      const inv = inventory[m.id];

      if (inv && Number(inv.remaining) <= 5) {
        alerts.push(`
          <div class="alert danger">
            Thuốc <b>${esc(m.name)}</b> sắp hết:
            còn ${Number(inv.remaining)} đơn vị theo số lượng đã nhập.
          </div>
        `);
      }
    });

    $('alertList').innerHTML = alerts.length
      ? alerts.join('')
      : `
        <div class="alert good">
          Chưa ghi nhận cảnh báo bỏ lỡ/trễ nhiều lần
          hoặc tồn kho thấp trong dữ liệu hiện có.
        </div>
      `;

    // Bảng tồn kho
    $('inventoryTable').innerHTML = medicines.length
      ? medicines.map(m => {
          const inv = inventory[m.id];

          if (!inv) {
            return `
              <tr>
                <td>${esc(m.name)}</td>
                <td>—</td>
                <td>—</td>
                <td>Chưa nhập</td>
                <td>Chưa cập nhật</td>
              </tr>
            `;
          }

          const used = Math.max(
            0,
            Number(inv.initial) - Number(inv.remaining)
          );

          return `
            <tr>
              <td>${esc(m.name)}</td>
              <td>${inv.initial}</td>
              <td>${used}</td>
              <td>${inv.remaining}</td>
              <td>
                ${
                  Number(inv.remaining) <= 5
                    ? '<span class="tag missed">Sắp hết</span>'
                    : '<span class="tag done">Còn thuốc</span>'
                }
              </td>
            </tr>
          `;
        }).join('')
      : '<tr><td colspan="5">Chưa có thuốc.</td></tr>';

    // Bảng ghi chú sức khỏe
    $('healthTable').innerHTML = healthNotes.length
      ? [...healthNotes].reverse().map(n => `
          <tr>
            <td>${dateText(n.date)}</td>
            <td>${esc(n.medicineName || 'Không xác định')}</td>
            <td>${esc(n.type)}</td>
            <td>${esc(n.content)}</td>
          </tr>
        `).join('')
      : '<tr><td colspan="4">Chưa có ghi chú sức khỏe.</td></tr>';
  }

  // Tính chuỗi ngày tuân thủ
  function calculateStreak() {
    const dayMap = {};

    doseLogs.forEach(l => {
      (dayMap[l.date] ||= []).push(l);
    });

    let cursor = new Date();
    let streak = 0;

    while (true) {
      const key = [
        cursor.getFullYear(),
        String(cursor.getMonth()+1).padStart(2,'0'),
        String(cursor.getDate()).padStart(2,'0')
      ].join('-');

      const day = dayMap[key];

      if (
        !day ||
        !day.length ||
        day.some(l => !['done','late'].includes(l.status))
      ) {
        break;
      }

      streak++;
      cursor.setDate(cursor.getDate() - 1);
    }

    return streak;
  }

  $('refreshReportBtn').addEventListener('click', renderReport);
  $('reportPeriod').addEventListener('change', renderReport);
  $('reportMedicineFilter').addEventListener('change', renderReport);

  // Lưu tồn kho
  $('saveInventoryBtn').addEventListener('click', () => {
    const id = $('inventoryMedicine').value;
    const initial = Number($('inventoryInitial').value);
    const remaining = Number($('inventoryRemaining').value);

    if (
      !id ||
      !Number.isInteger(initial) ||
      !Number.isInteger(remaining) ||
      initial < 0 ||
      remaining < 0 ||
      remaining > initial
    ) {
      notify(
        'Thông tin tồn kho chưa hợp lệ',
        'Chọn thuốc và nhập số nguyên không âm. Số lượng còn lại không được lớn hơn ban đầu.'
      );
      return;
    }

    inventory[id] = {initial, remaining};

    saveStore('medcare_inventory', inventory);
    renderReport();

    notify('Đã lưu tồn kho', 'Số lượng tồn kho đã được cập nhật.');
  });

  // Lưu ghi chú sức khỏe
  $('healthDate').value = todayISO();

  $('saveHealthNoteBtn').addEventListener('click', () => {
    const content = $('healthContent').value.trim();

    if (!content) {
      notify(
        'Thiếu nội dung',
        'Hãy nhập triệu chứng, tác dụng không mong muốn hoặc lý do quên thuốc.'
      );
      return;
    }

    const med = medicines.find(
      m => m.id === $('healthMedicine').value
    );

    healthNotes.push({
      id:`note_${Date.now()}`,
      date:$('healthDate').value || todayISO(),
      medicineName:med?.name || '',
      type:$('healthType').value,
      content
    });

    saveStore('medcare_health_notes', healthNotes);

    $('healthContent').value = '';

    renderReport();

    notify(
      'Đã lưu ghi chú',
      'Ghi chú sức khỏe đã được lưu trên trình duyệt này.'
    );
  });

  // ==========================================
  // 8. TRA CỨU THUỐC OPENFDA
  // ==========================================

  function renderDrugCard(item) {
    const f = item.openfda || {};

    const name =
      f.brand_name?.[0] ||
      f.generic_name?.[0] ||
      'Chưa có tên';

    const active =
      f.generic_name?.[0] ||
      'Chưa cập nhật';

    const form =
      f.dosage_form?.[0] ||
      f.route?.[0] ||
      'Chưa cập nhật';

    const manufacturer =
      f.manufacturer_name?.[0] ||
      'Chưa cập nhật';

    const description =
      item.indications_and_usage?.[0] ||
      item.purpose?.[0] ||
      item.description?.[0] ||
      'Bản ghi không có mô tả.';

    const card = document.createElement('article');
    card.className = 'drug-card';

    card.innerHTML = `
      <h3>${esc(name)}</h3>
      <p><b>Hoạt chất:</b> ${esc(active)}</p>
      <p><b>Dạng/đường dùng:</b> ${esc(form)}</p>
      <p><b>Nhà sản xuất:</b> ${esc(manufacturer)}</p>
      <p>${esc(description.slice(0,420))}</p>
      <button class="btn secondary" type="button">
        Dùng tên này để tạo lịch
      </button>
    `;

    card.querySelector('button').addEventListener('click', () => {
      openMedicineModal();
      $('medicineName').value = name;
    });

    $('drugResults').appendChild(card);
  }

  function renderOfflineSampleDrugs(keyword = '') {
    const kw = keyword.trim().toLowerCase();
    const matched = kw
      ? SAMPLE_MEDICINES_50.filter(x =>
          x.name.toLowerCase().includes(kw) ||
          x.active.toLowerCase().includes(kw) ||
          x.note.toLowerCase().includes(kw)
        )
      : SAMPLE_MEDICINES_50;

    matched.forEach(item => {
      const card = document.createElement('article');
      card.className = 'drug-card';
      card.innerHTML = `
        <h3>${esc(item.name)}</h3>
        <p><b>Hoạt chất:</b> ${esc(item.active)}</p>
        <p><b>Dạng dùng:</b> ${esc(item.form)} · <b>Liều gợi ý:</b> ${esc(item.dose)}</p>
        <p><b>Nhà sản xuất:</b> ${esc(item.manufacturer)}</p>
        <p>${esc(item.note)}</p>
        <button class="btn secondary" type="button">
          Dùng thuốc này để tạo lịch
        </button>
      `;
      card.querySelector('button').addEventListener('click', () => {
        openMedicineModal();
        $('medicineName').value = item.name;
        $('medicineDose').value = item.dose;
        $('medicineTime').value = item.time;
        $('medicineFrequency').value = item.frequency;
        $('medicineMeal').value = item.meal;
        $('medicineNote').value = item.note;
      });
      $('drugResults').appendChild(card);
    });
    return matched.length;
  }

  async function searchDrugs(loadMore = false) {
    const qValue = loadMore
      ? apiQuery
      : $('drugSearch').value.trim();

    if (!qValue) {
      $('drugResults').innerHTML = '';
      $('loadMoreBtn').classList.add('hidden');
      const count = renderOfflineSampleDrugs('');
      $('apiMessage').textContent = `Đang hiển thị toàn bộ ${count} dữ liệu thuốc mẫu offline.`;
      return;
    }
    if (apiBusy) return;

    apiBusy = true;

    let localCount = 0;
    if (!loadMore) {
      apiQuery = qValue;
      apiSkip = 0;
      apiTotal = 0;
      $('drugResults').innerHTML = '';
      $('loadMoreBtn').classList.add('hidden');
      localCount = renderOfflineSampleDrugs(qValue);
    }

    $('apiMessage').textContent =
      'Đang truy vấn dữ liệu OpenFDA...';

    try {
      const safe = qValue.replace(/["\\]/g, ' ').trim();

      const params = new URLSearchParams({
        search:
          `openfda.brand_name:"${safe}" OR openfda.generic_name:"${safe}"`,
        limit:'100',
        skip:String(apiSkip)
      });

      const response = await fetch(
        `https://api.fda.gov/drug/label.json?${params}`
      );

      if (!response.ok) {
        throw new Error(
          response.status === 404
            ? 'Không tìm thấy bản ghi phù hợp.'
            : `Mã lỗi ${response.status}`
        );
      }

      const data = await response.json();

      apiTotal = data.meta?.results?.total || 0;

      (data.results || []).forEach(renderDrugCard);

      apiSkip += (data.results || []).length;

      $('apiMessage').textContent =
        `Đã tải ${apiSkip.toLocaleString('vi-VN')} / ` +
        `${apiTotal.toLocaleString('vi-VN')} bản ghi. ` +
        'Dữ liệu OpenFDA chủ yếu là nhãn thuốc Hoa Kỳ.';

      $('loadMoreBtn').classList.toggle(
        'hidden',
        apiSkip >= apiTotal || apiSkip >= 25000
      );

    } catch (err) {
      $('apiMessage').textContent =
        `Không lấy được dữ liệu: ${err.message} ` +
        'Hãy thử từ khóa tiếng Anh hoặc kiểm tra kết nối Internet.';

      if (!loadMore && localCount === 0) {
        $('drugResults').innerHTML = `
          <div class="empty">
            Không tìm thấy trong 50 dữ liệu thuốc mẫu hoặc trực tuyến.
          </div>
        `;
      } else if (!loadMore && localCount > 0) {
        $('apiMessage').textContent = `Tìm thấy ${localCount} kết quả trong 50 dữ liệu thuốc mẫu offline.`;
      }

    } finally {
      apiBusy = false;
    }
  }

  $('searchDrugBtn').addEventListener('click', () => {
    searchDrugs();
  });

  $('drugSearch').addEventListener('keydown', e => {
    if (e.key === 'Enter') searchDrugs();
  });

  $('loadMoreBtn').addEventListener('click', () => {
    searchDrugs(true);
  });

  // ==========================================
  // 9. CAMERA VÀ OCR
  // ==========================================

  async function stopCamera() {
    if (cameraStream) {
      cameraStream.getTracks().forEach(t => t.stop());
      cameraStream = null;
    }

    $('cameraVideo').srcObject = null;
    $('cameraArea').classList.add('hidden');
  }

  $('openCameraBtn').addEventListener('click', async () => {
    try {
      if (!navigator.mediaDevices?.getUserMedia) {
        throw new Error('Trình duyệt không hỗ trợ camera.');
      }

      cameraStream = await navigator.mediaDevices.getUserMedia({
        video:{facingMode:'environment'},
        audio:false
      });

      $('cameraVideo').srcObject = cameraStream;
      $('cameraArea').classList.remove('hidden');

      await $('cameraVideo').play();

    } catch (err) {
      notify(
        'Không mở được camera',
        esc(err.message) +
        ' Hãy chạy website bằng localhost/HTTPS và cấp quyền camera.'
      );
    }
  });

  $('captureBtn').addEventListener('click', () => {
    const video = $('cameraVideo');

    if (!video.videoWidth) {
      notify(
        'Camera chưa sẵn sàng',
        'Vui lòng đợi hình ảnh xuất hiện.'
      );
      return;
    }

    const canvas = document.createElement('canvas');

    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;

    canvas.getContext('2d').drawImage(
      video,
      0,
      0,
      canvas.width,
      canvas.height
    );

    stopCamera();
    runOCR(canvas.toDataURL('image/png'));
  });

  $('ocrFile').addEventListener('change', e => {
    const file = e.target.files[0];

    if (file) runOCR(file);

    e.target.value = '';
  });

  async function runOCR(source) {
    if (!window.Tesseract) {
      notify(
        'Thiếu thư viện OCR',
        'Không tải được Tesseract.js. Kiểm tra kết nối Internet.'
      );
      return;
    }

    $('ocrStatus').textContent =
      'Đang nhận diện chữ trong ảnh...';

    try {
      const result = await Tesseract.recognize(
        source,
        'eng+vie',
        {
          logger:m => {
            if (m.status === 'recognizing text') {
              $('ocrStatus').textContent =
                `Đang nhận diện: ${Math.round((m.progress || 0)*100)}%`;
            }
          }
        }
      );

      const rawLines = result.data.text
        .split(/\r?\n/)
        .map(x => x.trim())
        .filter(x => x.length >= 3);

      const NOISE_RE = /(bệnh viện|phòng khám|đơn thuốc|họ tên|tên bệnh|năm sinh|tuổi|giới tính|nam|nữ|địa chỉ|số điện thoại|sdt|chẩn đoán|bác sĩ|ngày khám|lời dặn|tái khám|cộng hòa|độc lập|bhyt|mã số|kham|thuộc|chữ ký)/i;
      const DRUG_UNIT_RE = /\b(\d+\s*(mg|mcg|g|ml|iu|ui)|viên|gói|ống|giọt|vỉ|lọ|tuýp|chai)\b/i;
      const DOSE_EXTRACT_RE = /\b(\d+(?:[.,]\d+)?\s*(?:viên|gói|ống|giọt|ml|muỗng|thìa)(?:\s*\/\s*(?:lần|ngày))?)\b/i;

      const parsed = [];
      const seen = new Set();

      rawLines.forEach(line => {
        if (NOISE_RE.test(line)) return;

        const cleaned = line
          .replace(/^[\d.)\-\s•*+]+/, '')
          .replace(/[|_=~`$#@]+/g, ' ')
          .replace(/\s+/g, ' ')
          .trim();

        if (cleaned.length < 3) return;
        const lower = cleaned.toLowerCase();

        // 1) Khớp với danh mục 50 thuốc mẫu có sẵn
        const matchedSample = SAMPLE_MEDICINES_50.find(s => {
          const baseName = s.name.split(/\s+\d/)[0].toLowerCase();
          return lower.includes(baseName) || lower.includes(s.active.toLowerCase());
        });

        if (matchedSample) {
          const doseMatch = cleaned.match(DOSE_EXTRACT_RE);
          const name = matchedSample.name;
          const dose = doseMatch ? doseMatch[1] : matchedSample.dose;
          const key = name.toLowerCase();
          if (!seen.has(key)) {
            seen.add(key);
            parsed.push({ name, dose });
          }
          return;
        }

        // 2) Không nằm trong 50 thuốc mẫu thì chỉ nhận dòng có đơn vị thuốc rõ ràng
        if (!DRUG_UNIT_RE.test(cleaned)) return;

        const letters = (cleaned.match(/[a-zA-ZÀ-ỹ]/g) || []).length;
        if (letters < 4) return;

        const doseMatch = cleaned.match(DOSE_EXTRACT_RE);
        const dose = doseMatch ? doseMatch[1] : '1 viên';
        const nameOnly = cleaned
          .replace(DOSE_EXTRACT_RE, '')
          .replace(/\b(uống|ngày|sáng|trưa|chiều|tối|lần|sau ăn|trước ăn|cùng bữa ăn)\b.*/i, '')
          .replace(/[-–:,;.]+$/, '')
          .trim();

        if (nameOnly.length < 3) return;
        const key = nameOnly.toLowerCase();
        if (!seen.has(key)) {
          seen.add(key);
          parsed.push({ name: nameOnly, dose });
        }
      });

      ocrCandidates = parsed.slice(0, 20);

      if (!ocrCandidates.length) {
        $('ocrStatus').textContent =
          'Không nhận diện được dòng văn bản phù hợp.';
        return;
      }

      $('ocrMedicineRows').innerHTML =
        ocrCandidates.map((x,i) => `
          <label class="ocr-row">
            <input type="checkbox" data-ocr="${i}" checked>
            <span>
              <input type="text" data-name="${i}" value="${esc(x.name)}">
              <small>
                Liều mặc định chỉ là gợi ý nhập liệu,
                hãy sửa theo đơn thuốc.
              </small>
              <input type="text" data-dose="${i}"
                value="${esc(x.dose)}" placeholder="Liều dùng">
            </span>
          </label>
        `).join('');

      $('ocrModal').classList.remove('hidden');

      $('ocrStatus').textContent =
        'Nhận diện xong. Vui lòng kiểm tra kỹ từng dòng.';

    } catch (err) {
      $('ocrStatus').textContent =
        'OCR thất bại: ' + err.message;
    }
  }

  // Thêm các thuốc đã chọn từ kết quả OCR
  $('addOcrMedicines').addEventListener('click', () => {
    document.querySelectorAll('[data-ocr]:checked').forEach(cb => {
      const i = cb.dataset.ocr;

      const name = q(`[data-name="${i}"]`).value.trim();
      const dose = q(`[data-dose="${i}"]`).value.trim();

      if (name) {
        medicines.push({
          id:`med_${Date.now()}_${i}`,
          name,
          dose:dose || 'Chưa xác định',
          time:'08:00',
          frequency:'1 lần/ngày (cần kiểm tra)',
          advance:5,
          startDate:todayISO(),
          endDate:'',
          meal:'Không ghi rõ',
          note:'Được nhận diện từ ảnh; cần đối chiếu đơn thuốc.'
        });
      }
    });

    persistAll();

    closeModal('ocrModal');
    renderSchedule();
    renderReport();

    notify(
      'Đã thêm các mục được chọn',
      'Hãy mở từng thuốc để kiểm tra lại liều lượng, tần suất và giờ uống theo đơn kê.'
    );
  });


  // ==========================================
  // 9. NHẮC ĐO VÀ THEO DÕI CHỈ SỐ SỨC KHỎE
  // ==========================================
  let healthReminders = readStore('medcare_health_reminders', []);
  let measurements = readStore('medcare_measurements', []);

  function saveHealthData() {
    saveStore('medcare_health_reminders', healthReminders);
    saveStore('medcare_measurements', measurements);
  }

  function daysBetween(a, b) {
    const start = new Date(`${a}T00:00:00`);
    const end = new Date(`${b}T00:00:00`);
    return Math.floor((end - start) / 86400000);
  }

  function reminderDueToday(item, date) {
    if (date < item.startDate) return false;
    const day = new Date(`${date}T00:00:00`).getDay();
    if (item.frequency === 'weekdays') return day >= 1 && day <= 5;
    if (item.frequency === 'weekly') return daysBetween(item.startDate, date) % 7 === 0;
    return true;
  }

  function renderHealthReminders() {
    const host = $('healthReminderList');
    if (!healthReminders.length) {
      host.innerHTML = '<p class="empty">Chưa có lịch nhắc đo chỉ số.</p>';
      return;
    }
    host.innerHTML = healthReminders.map(item => `
      <div class="health-reminder-item">
        <div><b><i class="fa-solid fa-bell"></i> ${esc(item.metric)} · ${esc(item.time)}</b>
        <small>${item.frequency === 'daily' ? 'Hằng ngày' : item.frequency === 'weekdays' ? 'Thứ 2 – Thứ 6' : 'Mỗi tuần'} · Bắt đầu ${dateText(item.startDate)}${item.note ? ' · ' + esc(item.note) : ''}</small></div>
        <button type="button" data-remove-reminder="${esc(item.id)}" title="Xóa lịch"><i class="fa-solid fa-trash"></i></button>
      </div>
    `).join('');
  }

  function metricUnit(metric) {
    return ({'Cân nặng':'kg','Đường huyết':'mg/dL','Nhịp tim':'nhịp/phút','Giấc ngủ':'giờ','Huyết áp':'mmHg'})[metric] || '';
  }

  function updateMeasurementFields() {
    const metric = $('measurementMetric').value;
    const isBP = metric === 'Huyết áp';
    $('bpFields').classList.toggle('hidden', !isBP);
    $('singleValueLabel').classList.toggle('hidden', isBP);
    $('glucoseTypeLabel').classList.toggle('hidden', metric !== 'Đường huyết');
    $('measurementUnit').value = metricUnit(metric);
    $('measurementValue').required = !isBP;
    $('bpSystolic').required = isBP;
    $('bpDiastolic').required = isBP;
    $('measurementValue').placeholder = ({
      'Cân nặng':'Ví dụ: 60.5',
      'Đường huyết':'Ví dụ: 95',
      'Nhịp tim':'Ví dụ: 75',
      'Giấc ngủ':'Ví dụ: 7.5'
    })[metric] || 'Nhập kết quả';
  }

  function assessMeasurement(item) {
    const v = Number(item.value);
    if (item.metric === 'Huyết áp') {
      const [sys, dia] = item.value.split('/').map(Number);
      if (sys >= 140 || dia >= 90) return 'Kết quả cao hơn ngưỡng tham khảo (140/90 mmHg). Nghỉ ngơi, đo lại đúng cách và trao đổi với nhân viên y tế nếu tình trạng lặp lại.';
      if (sys < 90 || dia < 60) return 'Kết quả thấp hơn ngưỡng tham khảo (90/60 mmHg). Đo lại và trao đổi với nhân viên y tế, nhất là khi chóng mặt hoặc mệt.';
    }
    if (item.metric === 'Đường huyết') {
      if (item.glucoseType === 'Lúc đói' && v >= 126) return 'Đường huyết lúc đói ở mức cần được nhân viên y tế đánh giá (từ 126 mg/dL). Một lần đo không đủ để chẩn đoán.';
      if (item.glucoseType === 'Bất kỳ' && v >= 200) return 'Đường huyết bất kỳ ở mức cần được nhân viên y tế đánh giá (từ 200 mg/dL), đặc biệt nếu có triệu chứng.';
    }
    if (item.metric === 'Nhịp tim' && (v > 100 || v < 50)) return 'Nhịp tim nằm ngoài khoảng tham khảo thường gặp khi nghỉ (50–100 nhịp/phút). Đo lại sau khi nghỉ và trao đổi với nhân viên y tế nếu kéo dài hoặc có triệu chứng.';
    if (item.metric === 'Giấc ngủ' && v < 6) return 'Thời lượng ngủ dưới 6 giờ. Hãy theo dõi thêm thói quen ngủ và trao đổi với chuyên gia nếu tình trạng kéo dài.';
    return '';
  }

  function renderMeasurements() {
    const filter = $('measurementFilter').value;
    const rows = measurements
      .filter(x => filter === 'all' || x.metric === filter)
      .sort((a,b) => b.date.localeCompare(a.date) || b.createdAt.localeCompare(a.createdAt));

    $('measurementHistory').innerHTML = rows.length ? rows.map(item => `
      <tr>
        <td>${dateText(item.date)}</td><td>${esc(item.metric)}</td>
        <td><b>${esc(item.value)} ${esc(item.unit)}</b>${item.glucoseType ? `<br><small>${esc(item.glucoseType)}</small>` : ''}</td>
        <td>${esc(item.note || '—')}</td>
        <td><button class="mini-btn danger" data-delete-measurement="${esc(item.id)}">Xóa</button></td>
      </tr>
    `).join('') : '<tr><td colspan="5">Chưa có dữ liệu phù hợp.</td></tr>';

    const latestByMetric = ['Huyết áp','Cân nặng','Đường huyết','Nhịp tim','Giấc ngủ']
      .filter(metric => filter === 'all' || filter === metric)
      .map(metric => {
        const latest = measurements.filter(x => x.metric === metric).sort((a,b) => b.date.localeCompare(a.date) || b.createdAt.localeCompare(a.createdAt))[0];
        return latest ? {metric, latest} : null;
      }).filter(Boolean);

    $('measurementSummary').innerHTML = latestByMetric.length ? latestByMetric.map(({metric,latest}) => `
      <div class="measurement-tile"><small>${esc(metric)} · Gần nhất</small>
      <b>${esc(latest.value)} ${esc(latest.unit)}</b><span>${dateText(latest.date)}${latest.glucoseType ? ' · ' + esc(latest.glucoseType) : ''}</span></div>
    `).join('') : '<p class="empty">Chưa có dữ liệu đo. Hãy nhập kết quả để bắt đầu theo dõi.</p>';
  }

  $('healthReminderForm').addEventListener('submit', e => {
    e.preventDefault();
    healthReminders.push({
      id: `hr_${Date.now()}`,
      metric: $('reminderMetric').value,
      time: $('reminderTime').value,
      frequency: $('reminderFrequency').value,
      startDate: $('reminderStart').value || todayISO(),
      note: $('reminderNote').value.trim(),
      lastNotifiedDate: ''
    });
    saveHealthData();
    $('healthReminderForm').reset();
    $('reminderTime').value = '07:00';
    $('reminderStart').value = todayISO();
    renderHealthReminders();
    notify('Đã lưu lịch nhắc đo', 'Ứng dụng sẽ nhắc bạn khi đang mở vào thời điểm đã đặt. Hãy cho phép thông báo của trình duyệt để nhận thông báo ngoài màn hình.');
  });

  $('healthReminderList').addEventListener('click', e => {
    const btn = e.target.closest('[data-remove-reminder]');
    if (!btn) return;
    healthReminders = healthReminders.filter(x => x.id !== btn.dataset.removeReminder);
    saveHealthData();
    renderHealthReminders();
  });

  $('measurementMetric').addEventListener('change', updateMeasurementFields);
  $('measurementFilter').addEventListener('change', renderMeasurements);

  $('healthMeasurementForm').addEventListener('submit', e => {
    e.preventDefault();
    const metric = $('measurementMetric').value;
    let value;
    if (metric === 'Huyết áp') {
      const sys = Number($('bpSystolic').value);
      const dia = Number($('bpDiastolic').value);
      if (!sys || !dia || sys <= dia) {
        notify('Giá trị chưa hợp lệ', 'Hãy nhập huyết áp tâm thu lớn hơn huyết áp tâm trương.');
        return;
      }
      value = `${sys}/${dia}`;
    } else {
      value = Number($('measurementValue').value);
      if (!Number.isFinite(value) || value <= 0) {
        notify('Giá trị chưa hợp lệ', 'Hãy nhập một kết quả đo lớn hơn 0.');
        return;
      }
    }
    const item = {
      id: `measure_${Date.now()}`,
      metric,
      value: String(value),
      unit: metricUnit(metric),
      date: $('measurementDate').value || todayISO(),
      glucoseType: metric === 'Đường huyết' ? $('glucoseType').value : '',
      note: $('measurementNote').value.trim(),
      createdAt: new Date().toISOString()
    };
    measurements.push(item);
    saveHealthData();
    const warning = assessMeasurement(item);
    const alert = $('measurementAlert');
    alert.classList.remove('hidden','danger','good');
    if (warning) {
      alert.classList.add('danger');
      alert.textContent = `Cảnh báo tham khảo: ${warning}`;
    } else {
      alert.classList.add('good');
      alert.textContent = 'Đã lưu kết quả. Chỉ số này chưa chạm ngưỡng cảnh báo tham khảo được cài đặt trong ứng dụng.';
    }
    $('measurementNote').value = '';
    renderMeasurements();
  });

  $('measurementHistory').addEventListener('click', e => {
    const btn = e.target.closest('[data-delete-measurement]');
    if (!btn) return;
    measurements = measurements.filter(x => x.id !== btn.dataset.deleteMeasurement);
    saveHealthData();
    renderMeasurements();
  });

  $('requestHealthNotification').addEventListener('click', async () => {
    if (!('Notification' in window)) {
      notify('Trình duyệt chưa hỗ trợ', 'Bạn vẫn có thể nhận nhắc trong ứng dụng khi trang web đang mở.');
      return;
    }
    const permission = await Notification.requestPermission();
    notify(permission === 'granted' ? 'Đã bật thông báo' : 'Chưa cấp quyền thông báo',
      permission === 'granted' ? 'Bạn có thể nhận thông báo nhắc đo khi ứng dụng đang mở.' : 'Hãy bật quyền thông báo trong cài đặt trình duyệt nếu muốn sử dụng tính năng này.');
  });

  async function startHealthAlarm(dueItems) {
    try {
      await ensureAudio();

      activeAlarmLogIds = dueItems.map(x => `__health_${x.id}`);
      if (alarmTimer) clearInterval(alarmTimer);

      beepPattern();
      alarmTimer = setInterval(beepPattern, 1400);

      const html = dueItems.map(item => `
        <p>
          <b>${esc(item.metric)}</b> · ${esc(item.time)}
          ${item.note ? `<br><small>Ghi chú: ${esc(item.note)}</small>` : ''}
        </p>
      `).join('');

      $('noticeTitle').textContent = '🔔 Đến giờ đo chỉ số sức khỏe';
      $('noticeBody').innerHTML = `
        ${html}
        <p>Chuông sẽ tiếp tục kêu cho đến khi bạn xác nhận đã xem hoặc tắt chuông.</p>
      `;
      $('noticeActions').innerHTML = `
        <button class="btn primary" id="stopHealthAlarmBtn">Tắt chuông & Xác nhận</button>
      `;
      $('noticeModal').classList.remove('hidden');

      $('stopHealthAlarmBtn').addEventListener('click', () => {
        stopAlarm();
        closeModal('noticeModal');
      });

      if ('Notification' in window && Notification.permission === 'granted') {
        new Notification('Đến giờ đo chỉ số sức khỏe', {
          body: dueItems.map(x => `${x.metric} (${x.time})`).join(', ')
        });
      }
    } catch (err) {
      notify(
        'Đến giờ đo chỉ số sức khỏe',
        dueItems.map(x => `<b>${esc(x.metric)}</b> · ${esc(x.time)}`).join('<br>') +
        '<br><small>(Không phát được âm thanh: ' + esc(err.message) + ')</small>'
      );
    }
  }

  function checkHealthReminders() {
    const now = new Date();
    const date = todayISO();
    const time = `${String(now.getHours()).padStart(2,'0')}:${String(now.getMinutes()).padStart(2,'0')}`;
    const due = [];

    healthReminders.forEach(item => {
      if (item.time !== time || item.lastNotifiedDate === date || !reminderDueToday(item, date)) return;
      item.lastNotifiedDate = date;
      due.push(item);
    });

    if (due.length) {
      saveHealthData();
      startHealthAlarm(due);
    }
  }


  window.addEventListener('beforeunload', stopCamera);

  // ==========================================
  // 10. KHỞI TẠO ỨNG DỤNG
  // ==========================================

  renderProfile();

  $('reminderStart').value = todayISO();
  $('measurementDate').value = todayISO();
  updateMeasurementFields();
  renderHealthReminders();
  renderMeasurements();

  ensureLogsForDate(todayISO());

  renderOfflineSampleDrugs('');
  renderSchedule();
  renderReport();
  updateClock();

});