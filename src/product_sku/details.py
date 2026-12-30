"""Structured offer details from product-scoped page models, without network I/O."""
import math

from .models import (Attribute, Fulfillment, Logistics, Metrics, Packaging, PieceWeight,
                     SkuResult, TierPrice, Trade)
from .specification_images import safe_image_url


def _node(source: dict, *keys: str) -> dict:
    for key in keys:
        source = source.get(key)
        if not isinstance(source, dict):
            return {}
    return source


def _rows(value) -> list[dict]:
    return [row for row in value if isinstance(row, dict)] if isinstance(value, list) else []


def _text(value) -> str | None:
    return value.strip() or None if isinstance(value, str) else None


def _strings(value) -> list[str]:
    return [s for item in value if (s := _text(item))] if isinstance(value, list) else []


def _id(value) -> str | None:
    return str(value) if type(value) is int else _text(value)


def _int(value) -> int | None:
    return value if type(value) is int else None


def _number(value) -> float | None:
    if type(value) not in (int, float, str):
        return None
    try:
        number = float(value)
    except (ValueError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _flag(key: str, *sources: dict) -> bool | None:
    return next((s[key] for s in sources if isinstance(s.get(key), bool)), None)


def _product(result: SkuResult, offer: dict, business: dict) -> None:
    result.product_status = _text(offer.get('status'))
    result.offer_type = _text(offer.get('offerType'))
    result.top_category_id = _id(offer.get('topCategoryId'))
    result.second_category_id = _id(offer.get('secondCategoryId'))
    result.leaf_category_id = _id(offer.get('leafCategoryId'))
    result.leaf_category_name = _text(offer.get('leafCategoryName'))
    dates = _node(offer, 'offerSystemAttributes')
    result.create_date = _int(dates.get('createDate'))
    result.modify_date = _int(dates.get('modifyDate'))
    result.post_date = _int(dates.get('postDate'))
    result.expire_date = _int(dates.get('expireDate'))
    video = _node(offer, 'wirelessVideo')
    urls = _node(video, 'videoUrls')
    result.video_url = safe_image_url(urls.get('ios')) or safe_image_url(urls.get('android'))
    result.video_cover_url = safe_image_url(video.get('coverUrl'))
    result.cross_border_risk_passed = _flag('riskPassed', _node(business, 'offerCrossBorderModel'))
    result.attributes = [
        Attribute(name, _text(row.get('value')), _strings(row.get('values')), _id(row.get('fid')))
        for row in _rows(offer.get('featureAttributes')) if (name := _text(row.get('name')))
    ]


def _seller(result: SkuResult, seller: dict, shop: dict, sign: dict) -> None:
    result.company_name = (_text(seller.get('companyName')) or _text(shop.get('authCompanyName'))
                           or _text(shop.get('companyName')))
    result.login_id = _text(seller.get('loginId'))
    result.winport_url = safe_image_url(seller.get('winportUrl'))
    result.card_type = _text(shop.get('cardType'))
    result.repeat_rate_3m = _text(shop.get('byrRepeatRate3m'))
    result.service_score = _text(shop.get('sellerSlrServiceScore'))
    sources = sign, _node(sign, 'signs'), _node(seller, 'sellerSign', 'signs')
    result.is_tp = _flag('isTp', *sources)
    result.is_slsj = _flag('isSlsj', *sources)
    result.is_industry_seller = _flag('isIndustrySeller', *sources)
    result.is_factory_dealer = _flag('isFactoryDealer', *sources)
    result.is_ease_buy_dealer = _flag('isEaseBuyDealer', *sources)


def _fulfillment(offer: dict, business: dict, desc: dict, data: dict) -> Fulfillment:
    limit = _node(business, 'deliveryLimitTimeModel')
    days = _int(limit.get('limitTimeDay'))
    sign = _node(offer, 'offerSign')
    flags = _node(sign, 'offerModelSign')
    protections = _rows(business.get('buyerProtectionModel')) + _rows(desc.get('protectionInfoList'))
    names = dict.fromkeys(name for p in protections if (name := _text(p.get('serviceName'))))
    hours = next((h for p in protections if (h := _int(p.get('agreeDeliveryHours'))) is not None), None)
    return Fulfillment(
        limit_time_day=days if days is not None else _int(desc.get('deliveryLimit')),
        limit_time_desc=_text(limit.get('limitTimeDesc')),
        expect_send_hour=_int(limit.get('expectSendHour')),
        expect_time_desc=_text(limit.get('expectTimeDesc')),
        order_cnt_level_text=_text(limit.get('orderCntLevelText')),
        delivery_service_name=_text(_node(business, 'buyerProtectionAttrs').get('delivery_service_name')),
        agree_delivery_hours=hours, offer_supply=_text(business.get('offerSupply')),
        pre_sale_offer=_flag('preSaleOffer', sign), pre_sell=_flag('preSell', sign),
        only_n_processing_offer=_flag('onlyNPorcessingOffer', sign),
        stock_reserve_light_offer=_flag('stockReserveLightOffer', sign),
        stock_processing_light_offer=_flag('stockProcessingLightOffer', sign),
        offer_support_online_trade=_flag('offerSupportOnlineTrade', sign),
        is_supply_stock_offer=_flag('isSupplyStockOffer', flags),
        is_supply_process_offer=_flag('isSupplyProcessOffer', flags),
        is_cross_border_offer=_flag('isCrossBorderOffer', flags),
        fx_48h_pickup_assr=_flag('fx48hPickupAssr', flags),
        seven_days_refund=_flag('sevenDaysRefund', data), service_names=list(names),
        ease_buy_texts=_strings(_node(data, 'easeBuyDealer').get('showText')),
    )


def _logistics(freight: dict) -> Logistics:
    return Logistics(
        location=_text(freight.get('location')), location_code=_id(freight.get('locationCode')),
        location_division_code=_id(freight.get('locationDivisionCode')),
        delivery_fee=_text(freight.get('deliveryFee')), total_cost=_number(freight.get('totalCost')),
        free_deliver_fee=_flag('freeDeliverFee', freight),
        marketing_free_postage=_flag('marketingFreePostage', freight),
        free_end_amount=_number(freight.get('freeEndAmount')),
        official_logistics=_flag('officialLogistics', freight),
        logistics_text=_text(freight.get('logisticsText')),
    )


def _trade(trade: dict, consign: dict) -> Trade:
    mix = _node(trade, 'mixModel')
    prices = _rows(_node(trade, 'offerPriceModel').get('currentPrices'))
    return Trade(
        begin_amount=_int(trade.get('beginAmount')), can_booked_amount=_int(trade.get('canBookedAmount')),
        unit=_text(trade.get('unit')), min_price=_text(trade.get('minPrice')),
        max_price=_text(trade.get('maxPrice')), price_display=_text(trade.get('priceDisplay')),
        sku_trade_supported=_flag('skuTradeSupported', trade),
        support_one_piece_retail=_flag('supportOnePieceRetail', trade),
        has_promotion=_flag('hasPromotion', trade),
        current_prices=[TierPrice(_int(row.get('beginAmount')), _text(row.get('price'))) for row in prices],
        support_mix=_flag('supportMix', mix), mix_amount=_int(mix.get('mixAmount')),
        mix_number=_int(mix.get('mixNumber')), mix_one_for_sale=_flag('mixOneForSale', mix),
        consign_offer=_flag('consignOffer', consign), has_consign_price=_flag('hasConsignPrice', consign),
        support_distribution=_flag('supportDistribution', _node(consign, 'consignSign')),
    )


def _metrics(desc: dict, business: dict, data: dict) -> Metrics:
    sales = _int(_node(data, 'orderParamModel', 'orderParam').get('saledCount'))
    rates = _node(business, 'rateInfo')
    return Metrics(
        pay_order_30d=_text(_node(desc, 'dataDesc').get('payOrder30DayStr')),
        sale_count=sales if sales is not None else _int(_node(data, 'tempModel').get('saledCount')),
        favor_count=_int(business.get('favorCount')), uv_7d=_int(desc.get('offerUVOf7Day')),
        good_rate=_number(rates.get('goodRates')), goods_grade=_number(rates.get('goodsGrade')),
    )


def extract_details(result: SkuResult, models: list[dict], verified_roots: list[dict]) -> None:
    if not models:
        return
    # Multiple page scripts can supply different sections. Prefer the first verified
    # occurrence of each field; never search recommendations or other arbitrary nodes.
    def section(key: str) -> dict:
        return {k: v for model in reversed(models) for k, v in _node(model, key).items()}

    def belongs(node: dict) -> bool:
        return all(str(node[k]) == result.product_id for k in ('offerId', 'productId', 'itemId') if k in node)

    data = {}
    for root in reversed(verified_roots):
        fields = _node(root, 'result', 'data', 'Root', 'fields')
        candidate = _node(fields, 'dataJson')
        if all(belongs(n) for n in (fields, candidate, _node(candidate, 'offerBaseInfo'))):
            data.update(candidate)
    offer = section('offerDetail')
    business = section('detailBusiness')
    desc = section('detailDescription')
    if not belongs(desc):
        desc = {}
    _product(result, offer, business)
    _seller(result, section('sellerModel'), _node(business, 'shopBaseInfo'), _node(data, 'sellerSign'))
    result.fulfillment = _fulfillment(offer, business, desc, data)
    freight = _node(desc, 'freightInfo')
    if freight:
        result.logistics = _logistics(freight)
    scale = _node(desc, 'pieceWeightScale')
    pieces = _rows(scale.get('pieceWeightScaleInfo')) if belongs(scale) else []
    if pieces or 'unitWeight' in freight:
        result.packaging = Packaging(_number(freight.get('unitWeight')), [
            PieceWeight(sku_id=_id(row.get('skuId')), weight=_number(row.get('weight')),
                        length=_number(row.get('length')), width=_number(row.get('width')),
                        height=_number(row.get('height')), volume=_number(row.get('volume')))
            for row in pieces
        ])
    result.trade = _trade(section('tradeModel'), section('consignModel'))
    result.metrics = _metrics(desc, business, data)
