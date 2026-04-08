/**
 * 重构脚本：将 RequirementMgtView.vue 中的业务函数替换为调用 store action
 */
const fs = require('fs')
const path = require('path')

const filePath = path.join(__dirname, '../src/views/RequirementMgt/RequirementMgtView.vue')
let content = fs.readFileSync(filePath, 'utf8')

let count = 0

// ── 替换工具函数 ──
function replaceOnce(old, next, label) {
  if (content.includes(old)) {
    content = content.replace(old, next)
    count++
    console.log(`✅ ${label}`)
  } else {
    console.log(`❌ 未找到: ${label}`)
  }
}

// ─── 1. submitComment ─────────────────────────────────────────────
replaceOnce(
  `const submitComment = async () => {
    if (!commentContent.value || commentContent.value === '<p><br></p>') {
        Message.warning('请输入评论内容')
        return
    }
    
    const newComment = {
        content: commentContent.value,
        create_time: new Date().toISOString().replace('T', ' ').substring(0, 19),
        create_by: userStore.name || '当前用户'
    }
    
    const currentComments = [...parsedComments.value, newComment]
    
    try {
        const isSub = currentDetail.value.is_sub || 
                      currentDetail.value.type_category === 'sub_requirement' ||
                      (typeof currentDetail.value.req_id === 'string' && currentDetail.value.req_id.startsWith('sub_'))
        let res

        if (isSub) {
             let subId = currentDetail.value.sub_req_id
             if (!subId && currentDetail.value.req_id) {
                 const reqIdStr = String(currentDetail.value.req_id)
                 if (reqIdStr.startsWith('sub_')) {
                     subId = reqIdStr.replace('sub_', '')
                 } else {
                     subId = reqIdStr
                 }
             }
             
             res = await updateSubRequirement({
                sub_req_id: parseInt(subId),
                comments: JSON.stringify(currentComments)
            })
        } else {
            res = await updateRequirement({
                req_id: currentDetail.value.req_id,
                comments: JSON.stringify(currentComments)
            })
        }
        
        if (res && res.code === 200) {
            Message.success('评论提交成功')
            currentDetail.value.comments = JSON.stringify(currentComments)
            commentContent.value = ''
            isCommentExpanded.value = false
        } else {
            Message.error(res?.msg || '提交评论失败')
        }
    } catch (e) {
        console.error(e)
        Message.error('提交评论失败')
    }
}`,
  `const submitComment = async () => {
  if (!commentContent.value || commentContent.value === '<p><br></p>') {
    Message.warning('请输入评论内容')
    return
  }
  const result = await store.submitComment(
    currentDetail.value,
    parsedComments.value,
    commentContent.value,
    userStore.name || '当前用户'
  )
  if (result.success) {
    Message.success('评论提交成功')
    currentDetail.value.comments = result.newCommentsJson
    commentContent.value = ''
    isCommentExpanded.value = false
  } else {
    Message.error(result.msg)
  }
}`,
  'submitComment'
)

// ─── 2. handleDetailAttachmentUpload ─────────────────────────────
replaceOnce(
  `const handleDetailAttachmentUpload = async (response) => {
    console.log('Attachment upload response:', response)
    if (response.code === 200) {
        const file = { name: response.data.name, url: response.data.url }
        const currentAttachments = parsedAttachments.value
        const newAttachments = [...currentAttachments, file]
        
        try {
            // Check if it's a sub-requirement based on is_sub property or type_category or ID format
            const isSub = currentDetail.value.is_sub || 
                          currentDetail.value.type_category === 'sub_requirement' ||
                          (typeof currentDetail.value.req_id === 'string' && currentDetail.value.req_id.startsWith('sub_'))
            
            console.log('Is sub-requirement:', isSub, 'Current Detail:', currentDetail.value)
            
            let res

            if (isSub) {
                 // Extract numeric ID
                 let subId = currentDetail.value.sub_req_id
                 if (!subId && currentDetail.value.req_id) {
                     const reqIdStr = String(currentDetail.value.req_id)
                     if (reqIdStr.startsWith('sub_')) {
                         subId = reqIdStr.replace('sub_', '')
                     } else {
                         subId = reqIdStr
                     }
                 }
                 
                 console.log('Updating sub-requirement:', subId)
                 
                 res = await updateSubRequirement({
                    sub_req_id: parseInt(subId),
                    attachments: JSON.stringify(newAttachments)
                })
            } else {
                console.log('Updating requirement:', currentDetail.value.req_id)
                res = await updateRequirement({
                    req_id: currentDetail.value.req_id,
                    attachments: JSON.stringify(newAttachments)
                })
            }
            
            console.log('Update response:', res)
            
            if (res && res.code === 200) {
                Message.success('附件上传成功')
                currentDetail.value.attachments = JSON.stringify(newAttachments)
            } else {
                Message.error(res?.msg || '更新附件失败')
            }
        } catch (e) {
            console.error('Update attachment failed:', e)
            Message.error('更新附件失败')
        }
    } else {
        Message.error(response.msg || '上传失败')
    }
}`,
  `const handleDetailAttachmentUpload = async (response) => {
  if (response.code === 200) {
    const file = { name: response.data.name, url: response.data.url }
    const newAttachments = [...parsedAttachments.value, file]
    const result = await store.updateAttachment(currentDetail.value, newAttachments)
    if (result.success) {
      Message.success('附件上传成功')
      currentDetail.value.attachments = JSON.stringify(newAttachments)
    } else {
      Message.error(result.msg)
    }
  } else {
    Message.error(response.msg || '上传失败')
  }
}`,
  'handleDetailAttachmentUpload'
)

// ─── 3. handleRemoveDetailAttachment ─────────────────────────────
replaceOnce(
  `const handleRemoveDetailAttachment = async (file) => {
    ElMessageBox.confirm('确定要删除该附件吗？', '提示', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
    }).then(async () => {
        const currentAttachments = parsedAttachments.value
        const newAttachments = currentAttachments.filter(item => item.url !== file.url)
        
        try {
            const isSub = currentDetail.value.is_sub || 
                          currentDetail.value.type_category === 'sub_requirement' ||
                          (typeof currentDetail.value.req_id === 'string' && currentDetail.value.req_id.startsWith('sub_'))
            let res

            if (isSub) {
                 let subId = currentDetail.value.sub_req_id
                 if (!subId && currentDetail.value.req_id) {
                     const reqIdStr = String(currentDetail.value.req_id)
                     if (reqIdStr.startsWith('sub_')) {
                         subId = reqIdStr.replace('sub_', '')
                     } else {
                         subId = reqIdStr
                     }
                 }
                 
                 res = await updateSubRequirement({
                    sub_req_id: parseInt(subId),
                    attachments: JSON.stringify(newAttachments)
                })
            } else {
                res = await updateRequirement({
                    req_id: currentDetail.value.req_id,
                    attachments: JSON.stringify(newAttachments)
                })
            }
            
            if (res && res.code === 200) {
                Message.success('附件删除成功')
                currentDetail.value.attachments = JSON.stringify(newAttachments)
            } else {
                Message.error(res?.msg || '删除附件失败')
            }
        } catch (e) {
            console.error(e)
            Message.error('删除附件失败')
        }
    }).catch(() => {})
}`,
  `const handleRemoveDetailAttachment = async (file) => {
  ElMessageBox.confirm('确定要删除该附件吗？', '提示', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    type: 'warning'
  }).then(async () => {
    const newAttachments = parsedAttachments.value.filter(item => item.url !== file.url)
    const result = await store.updateAttachment(currentDetail.value, newAttachments)
    if (result.success) {
      Message.success('附件删除成功')
      currentDetail.value.attachments = JSON.stringify(newAttachments)
    } else {
      Message.error(result.msg)
    }
  }).catch(() => {})
}`,
  'handleRemoveDetailAttachment'
)

// ─── 4. startEdit 中的 fetchReleasePlans 调用 ─────────────────────
replaceOnce(
  `  if (field === 'iteration_id' && currentDetail.value.project_id) {
    fetchReleasePlans(currentDetail.value.project_id)
  }`,
  `  if (field === 'iteration_id' && currentDetail.value.project_id) {
    store.fetchReleasePlans(currentDetail.value.project_id)
  }`,
  'startEdit 中的 fetchReleasePlans 调用'
)

// ─── 5. handleDelete ─────────────────────────────────────────────
// 找到 handleDelete 并找到 deleteFunc 相关代码
replaceOnce(
  `      try {
        const id = isSub ? row.req_id.replace('sub_', '') : row.req_id
        const deleteFunc = isSub ? deleteSubRequirement : deleteRequirement
        
        const res = await deleteFunc(id)
        if (res.code === 200) {
          Message.success('删除成功')
          // 如果当前打开的是该需求的详情页，则关闭详情页
          if (detailDrawerVisible.value && currentDetail.value.req_id === row.req_id) {
            detailDrawerVisible.value = false
          }
          store.fetchData()
        } else {
          Message.error(res.msg || '删除失败')
        }
      } catch (error) {
        console.error('Delete requirement failed:', error)
        Message.error('删除失败')
      }`,
  `      const id = isSub ? String(row.req_id).replace('sub_', '') : row.req_id
      const result = await store.deleteItem(id, isSub)
      if (result.success) {
        Message.success('删除成功')
        if (detailDrawerVisible.value && currentDetail.value.req_id === row.req_id) {
          detailDrawerVisible.value = false
        }
      } else {
        Message.error(result.msg)
      }`,
  'handleDelete 内部逻辑'
)

// ─── 6. handleProgressChange ─────────────────────────────────────
replaceOnce(
  `const handleProgressChange = async (val) => {
  try {
    const res = await updateRequirement({
      req_id: currentDetail.value.req_id,
      progress: val
    })
    if (res.code === 200) {
      Message.success('进度更新成功')
    } else {
      Message.error(res.msg || '进度更新失败')
    }
  } catch (error) {
    console.error('Update progress failed:', error)
    Message.error('进度更新失败')
  }
}`,
  `const handleProgressChange = async (val) => {
  const result = await store.updateProgress(currentDetail.value.req_id, val)
  if (result.success) {
    Message.success('进度更新成功')
  } else {
    Message.error(result.msg)
  }
}`,
  'handleProgressChange'
)

// 保存
fs.writeFileSync(filePath, content, 'utf8')
console.log(`\n共替换 ${count} 处，文件已保存`)
