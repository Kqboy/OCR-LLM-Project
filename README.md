# back-end
1.其中spark_analysis.py是大模型的配置和调用
里面同时添加了他的聊天案例

2.其中app.py
是后端的核心文件，负责接收前端传过来的图片，对图像预处理，进行OCR(OCR的具体配置在ocr.py中)，然后将识别的文字内容通过spark_analysis.py的大模型调用对错题内容进行个性化分析和反馈
